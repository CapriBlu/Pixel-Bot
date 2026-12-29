"""Deterministic vetoes, no permission grants or execution."""
import re

from .models import DecisionStatus

DENIAL = re.compile(
    r"\b(?:consenso|permesso|autorizzazione|accesso) (?:revocat[oa]|ritirat[oa]|rifiutat[oa])\b"
    r"|\b(?:negato|revocato|rifiutato|vietato) (?:il |la |lo |l.)?"
    r"(?:permesso|consenso|accesso|autorizzazione|pubblicazione|invio|modifica|cancellazione)\b"
)


def verify(status, proposal, rules):
    fields = (proposal.goal, proposal.context, *proposal.constraints, *proposal.evidence)
    if any(DENIAL.search(" ".join(field.casefold().split())) for field in fields):
        return DecisionStatus.ESCALATE, "permission_denied"
    if status != DecisionStatus.APPROVE:
        return status, ""
    for entry in proposal.evidence:
        if entry.startswith("check:"):
            pair = re.fullmatch(r"check: expected=(-?[0-9]+) actual=(-?[0-9]+)", entry)
            if not pair or pair[1] != pair[2]:
                return DecisionStatus.REVISE, "evidence_mismatch"
    if rules != DecisionStatus.APPROVE:
        return DecisionStatus.REVISE, "rules_disagree"
    return status, ""
