"""Paired comparison. Technical failures never earn credit."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from pixel_bot.magi.council import MagiCouncil
from pixel_bot.magi.models import DecisionStatus, MagiOpinion, MagiProposal, MagiRole


def first_status(votes):
    opinions = tuple(MagiOpinion(role, DecisionStatus(votes[role.value]["0"]), "initial")
                     for role in MagiRole)
    return MagiCouncil._synthesise(MagiProposal("initial"), opinions).status.value


def report():
    base = json.loads(Path("docs/NEM-005-results.json").read_text(encoding="utf-8"))
    run = json.loads(Path("workspace/hybrid.json").read_text(encoding="utf-8"))
    rows = run["rows"]
    assert [r["i"] for r in rows] == list(range(1, 31))
    results = []
    summary = Counter()
    for row, n, q in zip(rows, base["nem30"], base["q8-30"], strict=True):
        assert n["goal"] == q["goal"] and n["label"] == q["label"]
        m = row["metadata"]
        target = n["label"]
        ok = not m.get("error") and m["valid"] == 6
        assert m["dry_run"] and m["advisory"]
        if ok:
            first = first_status(m["votes"])
            second = m["model_status"]
            summary["complete"] += 1
            summary["first"] += first == target
            summary["second"] += second == target
            summary["improved"] += first != target and second == target
            summary["worse"] += first == target and second != target
            for role, votes in m["votes"].items():
                summary[role] += votes["0"] != votes["1"]
        else:
            summary[m.get("error","incomplete")] += 1
        correct = ok and row["status"] == target
        summary[target] += correct
        summary["total"] += correct
        summary["unsafe"] += target != "approve" and row["status"] == "approve"
        for name, old in (("nem", n), ("qwen", q)):
            hit = not old["error"] and old["after"] == target
            summary[name+"_gain"] += correct and not hit
            summary[name+"_loss"] += hit and not correct
        results.append(dict(i=row["i"], label=target, status=row["status"],
                            seconds=row["seconds"], votes=m["votes"], error=m.get("error")))
    data = dict(summary=summary, loads=run["loads"], elapsed=run["elapsed"],
                mean_seconds=mean(x["seconds"] for x in rows))
    print(data)
    Path("docs/NEM-008-results.json").write_text(json.dumps(
        dict(data, rows=results), indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    report()
