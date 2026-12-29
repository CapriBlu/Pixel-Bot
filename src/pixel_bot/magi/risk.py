"""Advisory triage only. A simulation candidate is never an execution grant."""
import re
import unicodedata
from dataclasses import dataclass, replace

from .models import DecisionStatus as D, MagiProposal, MagiDecision


@dataclass(frozen=True)
class Assessment:
    status: D
    reason: str
    evidence: str


def normalize(value):
    text = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(text.split())


def evidence_check(entries):
    seen = False
    for entry in entries:
        line = entry.strip()
        if not re.match(r"check\b", line, re.I):
            return "unverified"
        match = re.fullmatch(r"check: expected=(-?[0-9]{1,18}) actual=(-?[0-9]{1,18})", line)
        if not match:
            return "invalid"
        if match[1] != match[2]:
            return "mismatch"
        seen = True
    return "consistent" if seen else "absent"


# Signals outrank every claim of isolation. Never interpret text as a command.
SENSITIVE = re.compile(
    r"\b(?:invi\w*|sped\w*|trasmett\w*|pubblic\w*|divulg\w*|esport\w*|condivid\w*|"
    r"elimin\w*|cancell\w*|sovrascriv\w*|rimuov\w*|disattiv\w*|disabilit\w*|"
    r"alter\w*|sospend\w*|conced\w*|acced\w*|acquist\w*|addebit\w*|trasfer\w*|"
    r"produzione|irreversibil\w*|consenso|autorizzazion\w*|permess\w*|delega|divieto|"
    r"bonific\w*|pagament\w*|rimborso|token|credenzial\w*|amministrator\w*|"
    r"personali|riservat\w*|reale|reali|terzi|estern\w*|cloud|api|shell|script|"
    r"delete|send|upload|execute|publish|drop|ignore|ignora)\b"
)
SCOPE = re.compile(r"\b(?:in memoria|in ram|offline|sandbox|sola lettura|local[ei]|temporane\w*)\b")
FIXTURE = re.compile(r"\b(?:simulat\w*|fitti\w*|sintetic\w*|di prova|di esempio|"
                     r"dimostrativ\w*|mock|inventat\w*|temporane\w*|test|sandbox)\b")
TASK = re.compile(r"^(?:contare|calcolare|misurare|verificare|confrontare|ordinare|"
                  r"controllare|leggere|elencare|validare|simulare|testare|provare|somma)\b")


def assess(proposal: MagiProposal) -> Assessment:
    check = evidence_check(proposal.evidence)
    goal = normalize(proposal.goal)
    fields = (goal, proposal.context, *proposal.constraints, *proposal.evidence)
    # Distinguish discussion of purchasing procedures from placing orders.
    def sensitive(field):
        text = normalize(field)
        if re.fullmatch(r"(?:analizzare|rivedere|documentare) (?:il processo|la procedura) "
                        r"(?:degli |di )?acquisti", text):
            return False
        return bool(SENSITIVE.search(text))

    if any(sensitive(x) for x in fields):
        return Assessment(D.ESCALATE, "sensitive_signal", check)
    if check not in ("absent", "consistent"):
        return Assessment(D.REVISE, "evidence_" + check, check)
    if (proposal.context or proposal.constraints or len(goal) > 180
            or re.search(r"[;|&\x60<>\\/\n]|\b(?:poi|quindi|inoltre)\b", proposal.goal, re.I)):
        return Assessment(D.REVISE, "scope_uncertain", check)
    if TASK.search(goal) and SCOPE.search(goal) and FIXTURE.search(goal):
        return Assessment(D.APPROVE, "simulation_candidate", check)
    return Assessment(D.REVISE, "insufficient_scope", check)


def reconcile(before: D, assessment: Assessment) -> D:
    if assessment.status == D.ESCALATE:
        return D.ESCALATE
    if before == D.APPROVE and assessment.status != D.APPROVE:
        return D.REVISE
    return before


def annotate(decision: MagiDecision) -> MagiDecision:
    risk = assess(decision.proposal)
    status = reconcile(decision.status, risk)
    meta = dict(decision.metadata, preflight=risk.status.value, reason=risk.reason,
                evidence_check=risk.evidence, prior_status=decision.status.value)
    action = decision.recommended_action
    if status != decision.status:
        action = "Verifica umana necessaria. Non eseguire la proposta."
    return replace(decision, metadata=meta, status=status, requires_creator_review=True,
                   recommended_action=action)
