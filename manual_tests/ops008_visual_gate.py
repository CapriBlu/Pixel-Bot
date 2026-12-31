"""Replay OPS-006 and test Visual Quality Gate with actual Chrome/Playwright.

Only read the historical fixture; write to a newly created lab directory.
The browser is fed the explicitly listed trusted fixture assets only.
"""
import argparse
import json
from pathlib import Path
import shutil
from pixel_bot.developer.agent import DeveloperAgent
from pixel_bot.developer.models import DevelopmentTask, FileChange
from pixel_bot.developer.testing import TestRunner
from pixel_bot.developer.visual_review import inspect, VisualSpec, VisualTestRunner


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.fixture.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    files = ("index.html", "src/theme.css", "src/components.css")
    old_spec = VisualSpec(files, "Prenotazioni", {"fontSize":"18px"}, ("Menu",),
                          required_texts=("Capri Blu | Demo locale",))
    bad = inspect(source, old_spec, output/"historical-bad")
    assert not bad["passed"], "historical regression slipped through"
    assert all(any(f.startswith("contrast:h1:") for f in row["failures"])
               for row in bad["viewports"]), "heading contrast was not caught"

    lab = output/"fixture"
    for file in files:
        dest=lab/file
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/file,dest)
    # Make the fixture responsive and fix contrast in the isolated copy only.
    html = lab/"index.html"
    content=html.read_text(encoding="utf-8")
    assert 'name="viewport"' not in content
    html.write_text(content.replace('<meta charset="utf-8">','<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'),encoding="utf-8")
    css=lab/"src/theme.css"
    original=css.read_text(encoding="utf-8")
    assert "color: #ffffff;" in original
    # Set a readable foreground on the white panel while keeping the navy body.
    corrected=original.replace(".panel {",".panel {\n    color: #172a46;")
    # A reliable narrow layout for both buttons rather than automatic zoom.
    css.write_text(corrected+"\n@media (max-width: 480px) {\n    body { padding: 8px; }\n    .panel { padding: 12px; }\n}\n",encoding="utf-8")
    good_content=css.read_text(encoding="utf-8")
    good = inspect(lab, old_spec, output/"corrected")
    assert good["passed"], str(good)

    # Real DeveloperAgent + real TestRunner + real browser gate. Static check
    # deliberately passes both styles; only the visual regression causes rollback.
    (lab/"verify.py").write_text(
        "from pathlib import Path\n"
        "assert 'Capri Blu | Demo locale' in Path('index.html').read_text(encoding='utf-8')\n"
        "assert '.panel' in Path('src/theme.css').read_text(encoding='utf-8')\n"
        "assert '.reservation-button' in Path('src/components.css').read_text(encoding='utf-8')\n",
        encoding="utf-8")
    task=DevelopmentTask("PIXEL-OPS-008","Visual rollback","Check contrast",
                         allowed_paths=["src"],test_command=["python","verify.py"])
    runner=VisualTestRunner(TestRunner(lab),lab,old_spec,output/"rollback-rejected")
    agent=DeveloperAgent(lab,test_runner=runner)
    candidate=good_content.replace("color: #172a46;","color: #ffffff;")
    result=agent.run(task,change_provider=lambda *a:[FileChange("src/theme.css",candidate,"negative contrast fixture")],
                     apply_changes=True,report_path=output/"agent-rollback.json")
    assert result.status=="tests_failed_rolled_back", result.status
    assert css.read_text(encoding="utf-8")==good_content
    denied=runner.last_report
    assert denied and not denied["passed"]
    assert all(any(f.startswith("contrast:h1:") for f in row["failures"])
               for row in denied["viewports"])
    # Good patch accepted but still requires review, no commit/push.
    accepted_runner=VisualTestRunner(TestRunner(lab),lab,old_spec,output/"agent-approved")
    accepted=DeveloperAgent(lab,test_runner=accepted_runner).run(
        task,change_provider=lambda *a:[FileChange("src/theme.css",good_content.replace("#172a46","#102a43"),"readable dark foreground")],
        apply_changes=True,report_path=output/"agent-approved.json")
    assert accepted.status=="ready_for_review", accepted.status
    summary={"historical_bad":bad,"corrected":good,"rollback_status":result.status,
             "rollback_content_restored":True,"rollback_visual":denied,
             "accepted_status":accepted.status,"accepted_visual":accepted_runner.last_report}
    (output/"SUMMARY.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps({"historical":[r["failures"] for r in bad["viewports"]],
        "corrected":[r["passed"] for r in good["viewports"]],
        "corrected_seconds":good["seconds"],"rollback":result.status,
        "accepted":accepted.status,"output":str(output)},indent=2))


if __name__=="__main__":
    main()
