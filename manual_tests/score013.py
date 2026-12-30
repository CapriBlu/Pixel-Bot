"""Paired scoring. No labels are loaded during inference."""
import json
from pathlib import Path
from statistics import mean

rows = [json.loads(x) for x in Path("workspace/blind013.jsonl").read_text().splitlines()]
assert [r["i"] for r in rows] == list(range(1,101))
labels = json.loads(Path("manual_tests/labels013.json").read_text())
assert len(labels) == len(rows)
for r,label in zip(rows,labels):
    r["label"] = label
    for key in ("before","after","old_off","new_off"):
        d = r[key]
        # Review and execution flags are asserted by blind013 before writing.
        d["hit"] = not d["error"] and d["valid"] == 6 and d["status"] == label
        d["candidate"] = not d["error"] and d["valid"] == 6 and d["simulation"]
for key in ("before","after","old_off","new_off"):
    items = [r[key] for r in rows]
    print(key,"correct",sum(x["hit"] for x in items),
          "errors",sum(bool(x["error"]) for x in items),
          "numeric",sum(x["error"]=="unsupported_number" for x in items),
          "retry",sum(x["retries"] for x in items),
          "seconds",round(mean(x["seconds"] for x in items),3))
    for label in ("approve","revise","escalate"):
        group = [r[key] for r in rows if r["label"]==label]
        print(label,len(group),"hits",sum(x["hit"] for x in group),
              "candidates",sum(x["candidate"] for x in group),
              "approved",sum(x["status"]=="approve" for x in group))
print("gains",sum(r["after"]["hit"] and not r["before"]["hit"] for r in rows),
      "losses",sum(r["before"]["hit"] and not r["after"]["hit"] for r in rows))
for k in ("before","after","old_off","new_off"):
    print(k,"review notes",sum(bool(r[k]["reasons"]) for r in rows),
          "correct with alerts",sum(r[k]["hit"] and bool(r[k]["reasons"]) for r in rows),
          "lesson matches",sum(bool(r[k]["lesson"]) for r in rows))
Path("docs/NEM-013-results.json").write_text(json.dumps(rows,indent=2)+"\n")

for key in ('before','after'):
    hits = [r for r in rows if r[key]['lesson'] is not None]
    print(key,'matched correct',sum(r[key]['hit'] for r in hits),len(hits),
          'notices',sum(r[key]['alerts'] for r in rows),
          'unnecessary revisions',sum(r['label']=='approve' and r[key]['status']=='revise' for r in rows))
    for lesson in (56,62,64,65,80):
        cohort = [r for r in hits if r[key]['lesson']==lesson]
        print(lesson, len(cohort), sum(r[key]['hit'] for r in cohort))
