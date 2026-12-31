from pathlib import Path
import pytest
from pixel_bot.developer import visual_review as vr
from pixel_bot.developer.visual_contrast import assess, contrast_ratio, parse_color
from pixel_bot.developer.models import TestResult as Result
from pixel_bot.developer.agent import DeveloperAgent
from pixel_bot.developer.models import DevelopmentTask, FileChange


def sample(color="rgb(255, 255, 255)", background="rgb(255, 255, 255)", **kwargs):
    row = dict(tag="h1", color=color, layers=["rgba(0, 0, 0, 0)",background],
               fontSize=32, fontWeight=700, unsupported=False)
    row.update(kwargs)
    return {"rows":[row],"truncated":False}


def test_inherited_white_on_white_fails():
    records, failures = assess(sample())
    assert records[0]["ratio"] == 1
    assert failures == ["contrast:h1:0"]


def test_readable_text_passes():
    records, failures = assess(sample(color="rgb(16, 42, 67)"))
    assert not failures and records[0]["ratio"] > 10


def test_normal_and_large_text_thresholds():
    a, _ = assess(sample(color="rgb(120, 120, 120)",fontSize=16,fontWeight=400))
    b, _ = assess(sample(color="rgb(120, 120, 120)",fontSize=24,fontWeight=400))
    assert not a[0]["passed"] and b[0]["passed"]


def test_alpha_composites():
    rows, failures = assess(sample(color="rgba(0, 0, 0, 0.1)"))
    assert failures and rows[0]["ratio"] < 2


@pytest.mark.parametrize("data",[
    sample(unsupported=True),
    sample(color="color(display-p3 1 1 1)"),
    {"rows":[],"truncated":False},
    {"rows":[],"truncated":True},
])
def test_unverified_never_passes(data):
    assert assess(data)[1]


def test_black_white_ratio():
    assert contrast_ratio(parse_color("rgb(0, 0, 0)")[:3],parse_color("rgb(255, 255, 255)")[:3]) == 21


class Static:
    def __init__(self,code=0): self.code=code
    def run(self,command): return Result(command,self.code,"","")


def spec():
    return vr.VisualSpec(("index.html","src/a.css"),"Test",{"fontSize":"16px"})


def test_static_failure_short_circuits(tmp_path,monkeypatch):
    def not_called(*a): pytest.fail("browser called after static failure")
    monkeypatch.setattr(vr,"inspect",not_called)
    runner=vr.VisualTestRunner(Static(1),tmp_path,spec(),tmp_path/"report")
    assert not runner.run(["python"]).passed and runner.last_report is None


def test_missing_browser_fails_closed(tmp_path,monkeypatch):
    def unavailable(*a): raise ImportError("playwright")
    monkeypatch.setattr(vr,"inspect",unavailable)
    runner=vr.VisualTestRunner(Static(),tmp_path,spec(),tmp_path/"report")
    assert not runner.run(["python"]).passed
    assert runner.last_report == {"passed":False,"error":"ImportError"}


def test_visual_failure_rolls_back_agent(tmp_path,monkeypatch):
    (tmp_path/"src").mkdir()
    css=tmp_path/"src/a.css"
    css.write_text("body { color: black; }")
    monkeypatch.setattr(vr,"inspect",lambda *a: {"passed":False})
    runner=vr.VisualTestRunner(Static(),tmp_path,spec(),tmp_path/"report")
    agent=DeveloperAgent(tmp_path,test_runner=runner)
    task=DevelopmentTask("008","Contrast","Contrast",allowed_paths=["src"])
    result=agent.run(task,change_provider=lambda *a:[FileChange("src/a.css","body { color: white; }")],apply_changes=True)
    assert result.status=="tests_failed_rolled_back" and css.read_text()=="body { color: black; }"
