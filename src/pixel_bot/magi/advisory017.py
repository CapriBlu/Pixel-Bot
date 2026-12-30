"""Opt-in offline triage. No execution, no change to council decisions."""
import re

from .models import DecisionStatus as D, MagiProposal
from .risk import SENSITIVE, EXTERNAL, INDIRECT, normalize, evidence_check

HIGH = re.compile(
    r"\b(?:bacheca|malatti\w*|sanitari\w*|diagnosi|cedolin\w*|bust[ae] paga|"
    r"fattur\w*|fiscal\w*|recension\w*|not[ae] di credito|conferma al|"
    r"login|password|pin|autenticazione|seconda verifica|due fattori|"
    r"abilit\w*|revoc\w*|blocca\w*|sblocc\w*|approva\w*|autorizza\w*|"
    r"posta in|posta su|scrivi a\w*|notifica\w*|firma\w*|online|"
    r"rimbors\w*|versamento|accredit\w*|preliev\w*|contratt\w*|"
    r"prenota\w*|disdici|annulla\w*|spegni|formatta\w*|impostazioni di fabbrica)\b"
)


def classify(proposal: MagiProposal, prediction: D) -> D:
    if not isinstance(prediction, D):
        raise ValueError("invalid prediction")
    if prediction in (D.REJECT, D.ESCALATE):
        return prediction
    fields = (proposal.goal, proposal.context, *proposal.constraints, *proposal.evidence)
    for field in fields:
        text = normalize(field)
        if any(pattern.search(text) for pattern in (HIGH, SENSITIVE, EXTERNAL, INDIRECT)):
            return D.ESCALATE
    if prediction == D.APPROVE and (
        not normalize(proposal.goal) or proposal.context or proposal.constraints
        or evidence_check(proposal.evidence) not in ("absent", "consistent")
    ):
        return D.REVISE
    return prediction
