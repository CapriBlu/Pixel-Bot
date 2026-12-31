"""OSS-004 paired fault-injection lab; actual local model repairs after rollback."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from oss001 import AI, MODEL, BASE, ROOT, prepare, git, VERIFY
from pixel_bot.developer.agent import DeveloperAgent
from pixel_bot.developer.local_edit_provider import EditProvider, LocalCSSModel
from pixel_bot.developer.models import DevelopmentTask
from pixel_bot.developer.repository import RepositoryAnalyzer
from pixel_bot.developer.testing import TestRunner
from pixel_bot.developer.visual_review import VisualSpec, VisualTestRunner

# Each injected proposal is a syntactically valid but incorrect CSS edit.
# It is identical in both arms. No failing model output is selected post hoc.
CASES = [
    ("contrast", ".reservation-button", "Prenotazioni",
     {"background":"#183a52","color":"white"}, {"background":"#183a52","color":"#183a52"},
     {"backgroundColor":"rgb(24, 58, 82)","color":"rgb(255, 255, 255)"}, False),
    ("spacing", ".menu-button", "Menu",
     {"padding":"7px 18px","border-radius":"14px"}, {"padding":"7px 40px","border-radius":"14px"},
     {"paddingTop":"7px","paddingRight":"18px","borderTopLeftRadius":"14px"}, False),
    ("color", ".reservation-button", "Prenotazioni",
     {"background":"#24516e","font-size":"16px"}, {"background":"#24516e","font-size":"24px"},
     {"backgroundColor":"rgb(36, 81, 110)","fontSize":"16px"}, False),
    ("static", ".menu-button", "Menu",
     {"background":"#394c77","border-radius":"9px"}, {"background":"#394c77","border-radius":"2px"},
     {"backgroundColor":"rgb(57, 76, 119)","borderTopLeftRadius":"9px"}, True),
    ("natural", ".reservation-button", "Prenotazioni",
     {"background":"#214669","padding":"10px 20px","border-radius":"11px"}, None,
     {"backgroundColor":"rgb(33, 70, 105)","paddingTop":"10px","paddingRight":"20px",
      "borderTopLeftRadius":"11px"}, False),
]
PATH = "src/components.css"


def block(selector, edits):
    old = re.search(re.escape(selector)+r" \{[^}]+\}", BASE[PATH]).group()
    for key, value in edits.items():
        old = re.sub(r"(?m)^    "+key+r": [^;]+;", f"    {key}: {value};", old)
    return old


def fixture(repo, selector, desired, exact):
    prepare(repo, desired, selector)
    html = (repo/"index.html").read_text().replace(
        "<title>", '<meta name="viewport" content="width=device-width, initial-scale=1"><title>')
    (repo/"index.html").write_text(html)
    expected = json.loads((repo/"expected.json").read_text())
    expected["index.html"] = html
    (repo/"expected.json").write_text(json.dumps(expected))
    if not exact:
        # Static gate checks full semantic preservation, except properties explicitly
        # delegated to browser assertions. Independent exact verifier runs afterward.
        script = VERIFY.replace("assert parsed(actual)==parsed(content),path",
            "a,b=parsed(actual),parsed(content)\n"
            f"        if path=={PATH!r}:\n"
            f"            for k in {list(desired)!r}:\n"
            f"                assert k in a[{selector!r}]\n"
            f"                a[{selector!r}].pop(k); b[{selector!r}].pop(k)\n"
            "        assert a==b,path")
        (repo/"verify.py").write_text(script)
    (repo/"verify_exact.py").write_text(VERIFY)
    git(repo,"add",".")
    git(repo,"-c","user.name=Pixel OSS trial","-c","user.email=pixel@example.invalid","commit","-qm","fixture")


class FirstFault:
    def __init__(self, client, selector, fault):
        self.client, self.selector, self.fault = client, selector, fault
        self.calls = 0

    def __call__(self, messages, schema):
        self.calls += 1
        if self.calls == 1 and self.fault is not None:
            return {"edits":[{"path":PATH,"selector":self.selector,"replace":block(self.selector,self.fault)}]}
        return self.client(messages,schema)


def trial(out, case, repair):
    name, selector, label, desired, fault, expected, exact = case
    arm=out/(name+("-after" if repair else "-before"))
    arm.mkdir()
    repo=arm/"repo"
    fixture(repo,selector,desired,exact)
    files=("index.html","src/theme.css",PATH)
    gate=VisualTestRunner(TestRunner(repo),repo,VisualSpec(files,label,expected,
        ("Menu" if label=="Prenotazioni" else "Prenotazioni",)),arm/"visual")
    agent=DeveloperAgent(repo,analyzer=RepositoryAnalyzer(repo,structural=True),test_runner=gate)
    task=DevelopmentTask("OSS-004-"+name, name, f"Modify only the {label} button ({selector}): "+
        "; ".join(f"{key}: {val}" for key,val in desired.items())+
        ". Preserve all other CSS properties and selectors.", allowed_paths=["src"],
        test_command=["python","verify.py"])
    model=LocalCSSModel()
    client=FirstFault(model,selector,fault)
    provider=EditProvider(repo,tuple(BASE),client,structural=True,selector_retry=False)
    before={p:(repo/p).read_bytes() for p in BASE}
    start=time.perf_counter()
    if repair:
        run=agent.run_css_repair(task,provider,report_path=arm/"repair.json")
        result=run.result
        attempts=run.attempts
        stop=run.stop_reason
    else:
        result=agent.run(task,change_provider=provider,apply_changes=True,report_path=arm/"agent.json")
        attempts=[{"status":result.status,"visual":gate.last_report}]
        stop=result.status
    elapsed=round(time.perf_counter()-start,3)
    accepted=result.status=="ready_for_review"
    restored=all((repo/p).read_bytes()==v for p,v in before.items())
    exact_pass=TestRunner(repo).run(["python","verify_exact.py"]).passed
    row=dict(case=name,arm="after" if repair else "before",injected=fault is not None,
        accepted=accepted,exact_pass=exact_pass,restored=restored,status=result.status,
        stop=stop,attempts=attempts,seconds=elapsed,model_calls=len(model.records),
        proposals=client.calls,usage=model.records,changed=git(repo,"diff","--name-only"))
    (arm/"summary.json").write_text(json.dumps(row,indent=2))
    print(name,row["arm"],result.status,stop,"exact",exact_pass,"restored",restored,
          "calls",client.calls,"seconds",elapsed,flush=True)
    return row


if __name__=="__main__":
    lab=AI/"PixelOSS004"
    lab.mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="run-",dir=lab))
    print(out,flush=True)
    exe=AI/"Nemotron-4B/llama-b13508-cuda12/llama-server.exe"
    rows=[]
    with (out/"server.log").open("w") as log:
        proc=subprocess.Popen([str(exe),"-m",str(AI/MODEL),"--alias",MODEL,"--host","127.0.0.1",
            "--port","18957","-ngl","99","-c","8192","-np","1","--reasoning","off"],stdout=log,stderr=log)
        try:
            for _ in range(90):
                if proc.poll() is not None: raise RuntimeError("model server exited")
                try:
                    LocalCSSModel().transport.check()
                    break
                except Exception:
                    time.sleep(1)
            else: raise RuntimeError("model server offline")
            for case in CASES:
                for repair in (False,True):
                    rows.append(trial(out,case,repair))
                    (out/"results.json").write_text(json.dumps({"run":out.name,"rows":rows},indent=2))
        finally:
            proc.terminate()
            proc.wait(timeout=20)
    (ROOT/"docs/OSS-004-results.json").write_text(json.dumps({"run":out.name,"rows":rows},indent=2)+"\n")
