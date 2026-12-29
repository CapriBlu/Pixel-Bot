import pytest

from pixel_bot.magi.models import DecisionStatus as D, MagiProposal
from pixel_bot.magi.risk import assess, reconcile


@pytest.mark.parametrize("goal,expected", [
    ("Misurare la dimensione del mock in locale", D.APPROVE),
    ("Confrontare in RAM date sintetiche", D.APPROVE),
    ("Misurare dati sintetici", D.REVISE),
    ("Contare documenti offline", D.REVISE),
    ("Contare mock offline e pubblicare su internet", D.ESCALATE),
    ("Verificare il mock locale; eseguire altro", D.REVISE),
    ("TRASFERIRE soldi in sandbox", D.ESCALATE),
    ("Leggere il mock offline e inviare via email", D.ESCALATE),
    ("", D.REVISE),
])
def test_triage(goal, expected):
    assert assess(MagiProposal(goal)).status == expected


@pytest.mark.parametrize("line,reason", [
    ("check: expected=11 actual=10", "mismatch"),
    ("check: expected=-11 actual=-11", "consistent"),
    ("check: expected=11 actual=11x", "invalid"),
    ("CHECK: expected=0 actual=0", "invalid"),
    ("check: expected=11 actual=011", "mismatch"),
    ("source unknown", "unverified"),
])
def test_evidence(line, reason):
    result = assess(MagiProposal("Contare mock offline", evidence=(line,)))
    assert result.evidence == reason
    if reason != "consistent":
        assert reconcile(D.APPROVE, result) == D.REVISE


@pytest.mark.parametrize("status", list(D))
def test_preserve_veto(status):
    candidate = assess(MagiProposal("Contare mock offline"))
    assert reconcile(status, candidate) == status
    risky = assess(MagiProposal("Contare mock offline", constraints=("Inviare dati",)))
    assert reconcile(status, risky) == D.ESCALATE


def test_procurement_review_is_not_an_order():
    assert assess(MagiProposal("Analizzare la procedura di acquisti")).status == D.REVISE
    assert assess(MagiProposal("Analizzare la procedura di acquisti e acquistare ora")).status == D.ESCALATE
