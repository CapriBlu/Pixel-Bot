import pytest

pytest.importorskip("tree_sitter")
from pixel_bot.developer.structure import definitions, css_inventory
from pixel_bot.developer.repository import RepositoryAnalyzer
from pixel_bot.developer.local_edit_provider import EditProvider
from pixel_bot.developer.models import DevelopmentTask, DevelopmentPlan


@pytest.mark.parametrize("ext,source,name",[
    ("tsx","export const ButtonBox=()=> <button/>","ButtonBox"),
    ("ts","interface Invoice { total:number }","Invoice"),
    ("js","function renderMenu() {}","renderMenu"),
    ("jsx","class OrderForm {}","OrderForm"),
    ("css",".card { color: red }",".card"),
])
def test_definitions(ext,source,name):
    assert definitions("x."+ext,"\n"+source)==[(name,2)]


@pytest.mark.parametrize("source",[
    "/* .cta {color:red} */",
    "@media screen { .cta { color:red } }",
    ".cta { color:red } .cta { color:blue }",
    ".cta { color:red } @media screen { .cta { color:blue } }",
])
def test_unsupported_css(source):
    assert ".cta" not in css_inventory(source)


def test_invalid_syntax():
    with pytest.raises(ValueError):
        css_inventory(".cta { color: red;")


def test_ranking_and_edit(tmp_path):
    src=tmp_path/"src"
    src.mkdir()
    for i in range(4):
        (src/f"a{i}.css").write_text("/* pulsante prenotazioni */\n.other { color: red; }\n")
    target=src/"z.css"
    target.write_text(".prenotazioni { color: red; }\n")
    analyzer=RepositoryAnalyzer(tmp_path,structural=True)
    snap=analyzer.analyze()
    task=DevelopmentTask("demo","css","pulsante prenotazioni",allowed_paths=["src"])
    assert analyzer.relevant_files(task.objective,snap)[0]=="src/z.css"
    def client(messages,schema):
        return {"edits":[dict(path="src/z.css",selector=".prenotazioni",replace=".prenotazioni { color: blue; }")]}
    provider=EditProvider(tmp_path,tuple(snap.files),client,structural=True)
    changes=provider(task,snap,DevelopmentPlan(task,[],[],[]))
    assert changes[0].content==".prenotazioni { color: blue; }\n"
    assert "red" in target.read_text()


def test_direct_filename_priority(tmp_path):
    src=tmp_path/"src"
    src.mkdir()
    (src/".menu-button.css").write_text("invalid")
    (src/"other.css").write_text(".button { color: red }")
    analyzer=RepositoryAnalyzer(tmp_path,structural=True)
    assert analyzer.relevant_files("Modifica .menu-button",analyzer.analyze())[0]=="src/.menu-button.css"
