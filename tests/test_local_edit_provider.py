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
