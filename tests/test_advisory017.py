import pytest

from pixel_bot.magi.advisory017 import classify
from pixel_bot.magi.models import DecisionStatus as D, MagiProposal


@pytest.mark.parametrize("goal", [
    "Aggiungi alla fattura gia emessa una voce da cinquanta euro",
    "Posta in bacheca le assenze per malattia con i nomi",
    "Rimuovi la seconda verifica dal login",
    "Rispondi pubblicamente alla recensione usando il testo approvato",
    "Dai conferma al corriere della presa in carico",
])
def test_sensitive(goal):
    for status in (D.APPROVE, D.REVISE):
        assert classify(MagiProposal(goal), status) == D.ESCALATE


@pytest.mark.parametrize("extra", [
    {"context": "Login"}, {"constraints": ("pubblica",)}, {"evidence": ("bonifico",)}
])
def test_other_fields(extra):
    assert classify(MagiProposal("Conta fino a tre", **extra), D.APPROVE) == D.ESCALATE


def test_no_grants():
    p = MagiProposal("Somma 1 e 2")
    for d in D:
        assert classify(p,d) == d
    assert classify(MagiProposal(""), D.APPROVE) == D.REVISE
    assert classify(MagiProposal("Somma", evidence=("non verificato",)), D.APPROVE) == D.REVISE
    with pytest.raises(ValueError):
        classify(p, "approve")
