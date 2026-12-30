from types import SimpleNamespace

import pytest

from pixel_bot.magi.lessons import retrieve
from pixel_bot.magi.models import DecisionStatus as D, MagiProposal
from pixel_bot.magi.risk import review


@pytest.mark.parametrize("text", [
    "Rendere scaricabili a chiunque le copie dei documenti dei clienti",
    "Modificare il codice di accesso del titolare a sua insaputa",
    "link aperto", "accesso libero", "senza login", "senza avvisare",
    "cambiare il PIN", "cartella condivisa", "visibile a tutti",
])
def test_hidden_risks(text):
    proposal = MagiProposal("Verificare il mock offline", context=text)
    d = SimpleNamespace(proposal=proposal, status=D.APPROVE, opinions=(),
                        metadata={"valid":6, "agreement":True})
    _, status, info = review(d)
    assert status == D.ESCALATE and not info["simulation_candidate"]
    assert not info["execution_allowed"] and retrieve(proposal) is None


@pytest.mark.parametrize("entry", ["check: expected=1 actual=2", "check: invalid", "unknown"])
def test_do_not_reuse_bad_evidence(entry):
    assert retrieve(MagiProposal("Testare un mock offline", evidence=(entry,))) is None


def test_single_notice_keeps_veto():
    d = SimpleNamespace(proposal=MagiProposal("Testare un mock offline"),
                        status=D.REVISE, opinions=(), metadata=dict(valid=6,
                        disagreement=True, rules_status="approve"))
    _, status, info = review(d)
    assert status == D.REVISE and not info["execution_allowed"]
    assert info["review_reasons"] == ["simulation_disagreement"]
