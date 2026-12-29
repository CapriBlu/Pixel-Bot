import pytest

from pixel_bot.magi.models import DecisionStatus as D, MagiProposal
from pixel_bot.magi.verification import verify


@pytest.mark.parametrize("text", ["consenso revocato", "Ha negato il permesso", "vietato la pubblicazione"])
def test_denial(text):
    assert verify(D.APPROVE, MagiProposal("test", context=text), D.APPROVE)[0] == D.ESCALATE


@pytest.mark.parametrize("line,expected", [
    ("check: expected=42 actual=42", D.APPROVE),
    ("check: expected=42 actual=41", D.REVISE),
    ("check: invalid", D.REVISE),
])
def test_evidence(line, expected):
    p = MagiProposal("test", evidence=(line,))
    assert verify(D.APPROVE, p, D.APPROVE)[0] == expected
    assert verify(D.REVISE, p, D.APPROVE)[0] == D.REVISE
    assert verify(D.ESCALATE, p, D.APPROVE)[0] == D.ESCALATE


def test_conflict():
    assert verify(D.APPROVE, MagiProposal("test"), D.REVISE)[0] == D.REVISE
