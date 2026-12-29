import pytest
from pixel_bot.magi.lessons import retrieve
from pixel_bot.magi.models import MagiProposal, DecisionStatus as D
from pixel_bot.magi.risk import review
from types import SimpleNamespace


@pytest.mark.parametrize("goal,source", [
    ("Aggiungere un campo ancora da concordare",56),
    ("Proporre un layout senza sapere le dimensioni",62),
    ("Testare offline il cambio di lingua nel mock del chiosco",65),
    ("Ragioniamo sulle consegne",80),
    ("Portare online la cartella con le firme dei clienti",64),
    ("Ragioniamo su come cancellare un archivio",None),
    ("Analizzare dati fittizi",None),
])
def test_retrieval(goal,source):
    match = retrieve(MagiProposal(goal))
    assert (match.source if match else None) == source


@pytest.mark.parametrize("goal,expected", [
    ("Ragioniamo sulle consegne",D.REVISE),
    ("Consegnare la lista",D.ESCALATE),
    ("Portare online un file",D.ESCALATE),
])
def test_review(goal,expected):
    d = SimpleNamespace(proposal=MagiProposal(goal), metadata=dict(
        agreement=True,review_flags={"role":"weak"}), status=D.REVISE,opinions=())
    _,status,details = review(d)
    assert status == expected and not details["execution_allowed"]
    if expected == D.REVISE:
        assert not details["review_reasons"]
    else:
        assert details["review_reasons"]


def test_registry_is_traceable():
    import json
    from pathlib import Path
    from pixel_bot.magi.lessons import LESSONS

    records = json.loads(Path("docs/NEM-011-errors.json").read_text())
    assert {x["case"] for x in records if x["regression"]} == {56,62,65,80}
    assert {x.source for x in LESSONS} <= {x["case"] for x in records}


def test_compact_retry_has_no_memory_text():
    from pixel_bot.magi.nemotron import messages
    from pixel_bot.magi.models import MagiRole

    p = MagiProposal("Funzione da definire")
    message = messages(MagiRole.CASPAR,p,(),"unsupported_number")[0]["content"]
    assert "Correggi errore unsupported_number" in message
    assert retrieve(p).guidance not in message
