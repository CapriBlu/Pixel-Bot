"""Synthetic paired search benchmark plus Qwen/Aider and Chrome validation."""
from pathlib import Path
import json
import statistics
import subprocess
import tempfile
import time

from oss001 import AI, MODEL, BASE, ROOT, TASKS, prepare, git
from pixel_bot.developer.agent import DeveloperAgent
from pixel_bot.developer.repository import RepositoryAnalyzer
from pixel_bot.developer.local_edit_provider import EditProvider, LocalCSSModel
from pixel_bot.developer.models import DevelopmentTask
from pixel_bot.developer.testing import TestRunner
from pixel_bot.developer.visual_review import VisualSpec, VisualTestRunner, inspect


def benchmark(root):
    (root/"src").mkdir(parents=True)
    cases=[]
    names=["Prenotazioni","Carrello","Delivery","Presenze","Ricevute","Fornitori"]
    for i,name in enumerate(names):
        for ext,symbol,source in (
            ("tsx",name+"Panel",f"export const {name}Panel = () => <div/>;"),
            ("ts","load"+name,f"export function load{name}(): number {{ return 1 }}"),
            ("js","update"+name,f"const update{name} = () => 1;"),
            ("css","."+name.lower()+"-button",f".{name.lower()}-button {{ color: red; }}")):
            path=f"src/{symbol if i%2 else 'widget'+str(i)}.{ext}"
            (root/path).write_text(source)
            cases.append(("Modifica "+symbol,path))
    report={}
    for flag in (False,True):
        analyzer=RepositoryAnalyzer(root,structural=flag)
        snapshot=analyzer.analyze()
        times=[]
        for _ in range(5):
            start=time.perf_counter()
            ranks=[analyzer.relevant_files(goal,snapshot,30).index(path)+1 for goal,path in cases]
            times.append(round(1000*(time.perf_counter()-start)/len(cases),3))
        report[str(flag)]=dict(top1=ranks.count(1),top3=sum(r<=3 for r in ranks),
                               ms=statistics.median(times),runs=times,ranks=ranks)
    return report


def demo(out):
    repo=out/"demo"
    name,goal,changes,selector=TASKS[0]
    prepare(repo,changes,selector)
    page=repo/"index.html"
    html=page.read_text().replace("<title>",'<meta name="viewport" content="width=device-width, initial-scale=1"><title>')
    page.write_text(html)
    exp=json.loads((repo/"expected.json").read_text())
    exp["index.html"]=html
    (repo/"expected.json").write_text(json.dumps(exp))
    git(repo,"add","index.html","expected.json")
    git(repo,"-c","user.name=Pixel OSS trial","-c","user.email=pixel@example.invalid","commit","-qm","viewport")
    files=("index.html","src/theme.css","src/components.css")
    pre=inspect(repo,VisualSpec(files,"Prenotazioni",{"backgroundColor":"rgb(176, 48, 64)"},("Menu",)),out/"before")
    spec=VisualSpec(files,"Prenotazioni",{"backgroundColor":"rgb(16, 42, 67)",
        "paddingTop":"8px","paddingRight":"16px","borderTopLeftRadius":"12px"},("Menu",))
    gate=VisualTestRunner(TestRunner(repo),repo,spec,out/"after")
    agent=DeveloperAgent(repo,analyzer=RepositoryAnalyzer(repo,structural=True),test_runner=gate)
    task=DevelopmentTask("OSS-003",name,goal,allowed_paths=list(BASE),test_command=["python","verify.py"])
    exe=AI/"Nemotron-4B/llama-b13508-cuda12/llama-server.exe"
    with (out/"server.log").open("w") as log:
        proc=subprocess.Popen([str(exe),"-m",str(AI/MODEL),"--alias",MODEL,"--host","127.0.0.1",
            "--port","18957","-ngl","99","-c","8192","-np","1","--reasoning","off"],stdout=log,stderr=log)
        try:
            client=LocalCSSModel()
            for _ in range(60):
                if proc.poll() is not None:
                    raise RuntimeError("server exited")
                try:
                    client.transport.check()
                    break
                except Exception:
                    time.sleep(1)
            else:
                raise RuntimeError("server offline")
            provider=EditProvider(repo,tuple(BASE),client,structural=True)
            result=agent.run(task,change_provider=provider,apply_changes=True,report_path=out/"agent.json")
            print(result.status,result.error,provider.metrics,flush=True)
            print("visual",pre["passed"],gate.last_report and gate.last_report["passed"])
            assert result.status=="ready_for_review" and result.changed_files==["src/components.css"]
            assert pre["passed"] and gate.last_report["passed"]
            return dict(before=pre,after=gate.last_report,status=result.status,usage=client.records,
                        metrics=provider.metrics,diff=git(repo,"diff","--stat"))
        finally:
            proc.terminate()
            proc.wait(timeout=20)


if __name__=="__main__":
    out=Path(tempfile.mkdtemp(prefix="run-",dir=AI/"PixelOSS003"))
    print(out)
    report=dict(search=benchmark(out/"search"),run=out.name)
    print(report)
    report["trial"]=demo(out)
    (ROOT/"docs/OSS-003-results.json").write_text(json.dumps(report,indent=2)+"\n")
