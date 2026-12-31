from pathlib import Path
import pytest
from pixel_bot.developer.local_edit_provider import exact_edit, EditProvider
from pixel_bot.developer.models import DevelopmentTask, DevelopmentPlan
from pixel_bot.developer.repository import RepositoryAnalyzer

def test_exact_preserves_unrelated():
    assert exact_edit("a\nb\nc\n","b\n","x\n")=="a\nx\nc\n"

@pytest.mark.parametrize("old,search",[("a\na\n","a\n"),("a\n","b\n"),("a\n","")])
def test_exact_rejected(old,search):
    with pytest.raises(ValueError):
        exact_edit(old,search,"x\n")

def test_provider_scope(tmp_path):
    (tmp_path/"a.css").write_text(".a { color: red; }\n")
    task=DevelopmentTask("x","x","a css",allowed_paths=["a.css"])
    snap=RepositoryAnalyzer(tmp_path).analyze()
    plan=DevelopmentPlan(task,[],[],[])
    def client(messages,schema):
        return {"edits":[{"path":"../b.css","selector":".a","replace":".a { color: blue; }"}]}
    with pytest.raises(ValueError):
        EditProvider(tmp_path,("a.css",),client)(task,snap,plan)
    assert (tmp_path/"a.css").read_text()==".a { color: red; }\n"

def test_provider_proposes_only(tmp_path):
    (tmp_path/"a.css").write_text(".a { color: red; }\n")
    task=DevelopmentTask("x","x","a css",allowed_paths=["a.css"])
    snap=RepositoryAnalyzer(tmp_path).analyze()
    plan=DevelopmentPlan(task,[],[],[])
    def client(messages,schema):
        return {"edits":[{"path":"a.css","selector":".a","replace":".a { color: blue; }"}]}
    assert EditProvider(tmp_path,("a.css",),client)(task,snap,plan)[0].content==".a { color: blue; }\n"
    assert (tmp_path/"a.css").read_text()==".a { color: red; }\n"


@pytest.mark.parametrize("source,replacement",[
    (".a { color: red; }\n.a { color: green; }\n",".a { color: blue; }"),
    (".a { color: red; }\n",".b { color: blue; }"),
    (".a { color: red; }\n",".a { background: url(https://example.invalid/x); }"),
])
def test_selector_guard(tmp_path,source,replacement):
    (tmp_path/"a.css").write_text(source)
    task=DevelopmentTask("x","x","a css",allowed_paths=["a.css"])
    snap=RepositoryAnalyzer(tmp_path).analyze()
    plan=DevelopmentPlan(task,[],[],[])
    def client(messages,schema):
        return {"edits":[{"path":"a.css","selector":".a","replace":replacement}]}
    with pytest.raises(ValueError):
        EditProvider(tmp_path,("a.css",),client)(task,snap,plan)
    assert (tmp_path/"a.css").read_text()==source


def test_selector_inventory_retry_is_atomic(tmp_path):
    import json
    a = tmp_path / "a.css"
    b = tmp_path / "b.css"
    a.write_text(".a { color: red; }\n")
    b.write_text(".b { color: green; }\n")
    task = DevelopmentTask("x", "x", "a b css", allowed_paths=["a.css", "b.css"])
    snap = RepositoryAnalyzer(tmp_path).analyze()
    plan = DevelopmentPlan(task, [], [], [])
    calls = []
    def client(messages, schema):
        calls.append(1)
        assert json.loads(messages[1]["content"])["selectors"] == {"a.css": [".a"], "b.css": [".b"]}
        return {"edits": [
            {"path": "a.css", "selector": ".a", "replace": ".a { color: blue; }"},
            {"path": "b.css", "selector": ".wrong" if len(calls) == 1 else ".b", "replace": ".b { color: navy; }"},
        ]}
    provider = EditProvider(tmp_path, ("a.css", "b.css"), client)
    changes = provider(task, snap, plan)
    assert len(calls) == 2 and provider.metrics["selector_retries"] == 1
    assert {c.path for c in changes} == {"a.css", "b.css"}
    assert a.read_text() == ".a { color: red; }\n"
    assert b.read_text() == ".b { color: green; }\n"


def test_duplicate_selector_rejected_after_one_retry(tmp_path):
    (tmp_path / "a.css").write_text(".a { color: red; }\n")
    task = DevelopmentTask("x", "x", "css", allowed_paths=["a.css"])
    calls = []
    def client(messages, schema):
        calls.append(1)
        return {"edits": [
            {"path": "a.css", "selector": ".a", "replace": ".a { color: blue; }"},
            {"path": "a.css", "selector": ".a", "replace": ".a { color: navy; }"},
        ]}
    with pytest.raises(ValueError):
        EditProvider(tmp_path, ("a.css",), client)(task, RepositoryAnalyzer(tmp_path).analyze(), DevelopmentPlan(task, [], [], []))
    assert len(calls) == 2
    assert (tmp_path / "a.css").read_text() == ".a { color: red; }\n"
