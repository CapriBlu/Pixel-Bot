"""Opt-in bounded local CSS repair; never publishes or expands the edit scope."""
from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

from .local_edit_provider import EditProvider, SelectorMismatch
from .models import DeveloperRunResult
from .visual_review import VisualTestRunner, PROPERTIES

# Inspired by OpenHands MIT with-retry.ts (bounded retry and terminal errors)
# and corrective-nudge events. No OpenHands runtime or remote services.
# See docs/licenses/OpenHands-OSS004.txt for provenance.


@dataclass
class RepairRun:
    result: DeveloperRunResult
    attempts: list[dict] = field(default_factory=list)
    stop_reason: str = ""

    def to_dict(self):
        return {"result": self.result.to_dict(), "attempts": self.attempts,
                "stop_reason": self.stop_reason}


def corrective_feedback(result, visual):
    """Fixed vocabulary only: never forward stdout, stderr or arbitrary DOM text."""
    if result.status != "tests_failed_rolled_back" or not result.test_result:
        return None
    if visual is None:
        if result.test_result.return_code == 1:
            return ("Static acceptance test failed. The rejected changes were rolled back. "
                    "Return a complete corrected patch satisfying every original criterion; "
                    "preserve all unrelated declarations. Do not edit tests.")
        return None
    if visual.get("error") or not visual.get("viewports"):
        return None
    issues = set()
    for row in visual["viewports"]:
        for failure in row.get("failures", []):
            kind, _, detail = failure.partition(":")
            if kind == "style" and detail in PROPERTIES:
                issues.add("incorrect computed " + detail)
            elif kind in {"contrast", "not_interactive", "covered", "outside_viewport",
                          "horizontal_overflow", "required_text_hidden_or_missing"}:
                issues.add(kind)
            else:  # infra failures, blocked requests, unsupported checks: stop
                return None
    if not issues:
        return None
    return ("Visual acceptance failed: " + ", ".join(sorted(issues)) +
            ". The rejected changes were rolled back. Return a complete corrected patch "
            "from the original files satisfying the goal and preserving unrelated styles. "
            "Ensure readable text contrast and visibility. Do not edit tests.")


def run_css_repair(agent, task, provider: EditProvider, *, max_attempts=3, report_path=None):
    """Trusted local fixture only. One model call per attempt, maximum three total.

    Every failed test is rolled back by DeveloperAgent before new inference.
    A repeated identical candidate is rejected before touching disk. No commit/push.
    """
    if type(max_attempts) is not int or not 1 <= max_attempts <= 3:
        raise ValueError("max_attempts must be between 1 and 3")
    if not isinstance(provider, EditProvider) or provider.root.resolve() != agent.repository_root:
        raise ValueError("local CSS provider required")
    root = agent.repository_root
    if not provider.files or len(set(provider.files)) != len(provider.files):
        raise ValueError("unique CSS allowlist required")
    targets = {}
    for rel in provider.files:
        path = root / rel
        if (not re.fullmatch(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_.-]+)*\.css", rel)
                or any(p.startswith(".") for p in rel.split("/"))
                or path.resolve().relative_to(root).as_posix() != rel
                or not path.is_file()
                or path.with_suffix(path.suffix + ".pixelbot.bak").exists()):
            raise ValueError("unsafe CSS path or existing backup")
        targets[rel] = path
    baseline = {rel: path.read_bytes() for rel, path in targets.items()}
    if report_path is not None:
        report_path = Path(report_path)
        if report_path.resolve().is_relative_to(root):
            raise ValueError("repair report must be outside fixture")
        if report_path.exists():
            raise ValueError("report already exists")
    seen = set()
    attempts = []
    feedback = provider.feedback
    runner = agent.test_runner
    visual_runner = isinstance(runner, VisualTestRunner)
    original_output = runner.output if visual_runner else None
    if visual_runner and report_path is None:
        raise ValueError("visual repair requires external report_path")
    if visual_runner and any(
        (report_path.parent / (report_path.stem + f"-attempt-{i}")).exists()
        for i in range(1, max_attempts + 1)
    ):
        raise ValueError("attempt evidence directory already exists")
    try:
        for index in range(1, max_attempts + 1):
            attempt = replace(provider, feedback=feedback, selector_retry=False, metrics={})
            rejected = None
            signature = None
            def propose(t, snapshot, plan):
                nonlocal rejected, signature
                try:
                    changes = attempt(t, snapshot, plan)
                except SelectorMismatch:
                    rejected = "selector_mismatch"
                    raise
                if not changes:
                    rejected = "no_change"
                    raise ValueError("empty CSS patch")
                paths = [c.path for c in changes]
                if len(set(paths)) != len(paths) or set(paths) - targets.keys():
                    raise ValueError("out-of-scope CSS patch")
                signature = sha256(json.dumps(sorted((c.path,c.content) for c in changes),
                                              ensure_ascii=False).encode()).hexdigest()
                if signature in seen:
                    rejected = "repeated_candidate"
                    raise ValueError("repeated rejected CSS patch")
                seen.add(signature)
                return changes
            if visual_runner:
                runner.last_report = None
                runner.output = report_path.parent / (report_path.stem + f"-attempt-{index}")
            start = perf_counter()
            result = agent.run(task, change_provider=propose, apply_changes=True)
            visual = runner.last_report if visual_runner else None
            passed = result.status == "ready_for_review"
            restored = all(path.exists() and path.read_bytes() == baseline[rel]
                           for rel, path in targets.items())
            next_feedback = None
            if not passed and restored:
                if rejected == "selector_mismatch":
                    next_feedback = ("Exact selector validation failed. Return a complete patch "
                                     "using only the inventory path and selector pairs.")
                elif not rejected:
                    next_feedback = corrective_feedback(result, visual)
            attempts.append({"attempt": index, "status": result.status, "candidate": signature,
                             "seconds": round(perf_counter()-start, 3),
                             "rollback_verified": restored if not passed else None,
                             "diagnostic": next_feedback, "rejected": rejected,
                             "visual": visual, "metrics": attempt.metrics})
            if passed:
                # The single-run agent leaves backup files on success; remove only
                # backups created in this run after successful gate.
                for rel in result.changed_files:
                    path = targets[rel]
                    path.with_suffix(path.suffix + ".pixelbot.bak").unlink(missing_ok=True)
                stop = "ready_for_review"
                break
            if not restored:
                stop = "rollback_not_verified"
                break
            if rejected and rejected != "selector_mismatch":
                stop = rejected
                break
            if next_feedback is None:
                stop = "non_retryable"
                break
            if index == max_attempts:
                stop = "attempt_budget"
                break
            feedback = (provider.feedback + "\n" + next_feedback).strip()
    finally:
        if visual_runner:
            runner.output = original_output
    run = RepairRun(result, attempts, stop)
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with report_path.open("x", encoding="utf-8") as file:
            json.dump(run.to_dict(), file, ensure_ascii=False, indent=2)
    return run
