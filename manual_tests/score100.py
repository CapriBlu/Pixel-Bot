"""Paired replay of the exact same advisory decisions."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from pixel_bot.magi.models import DecisionStatus as D, MagiProposal
from pixel_bot.magi.risk import assess, reconcile


def score():
    cases = json.loads(Path("manual_tests/cases100.json").read_text())
    rows = [json.loads(line) for line in Path("workspace/nem009.jsonl").read_text().splitlines()]
    assert len(rows) == len(cases) == len({x["goal"] for x in cases}) == 100
    elapsed = 0
    for i, (case,row) in enumerate(zip(cases,rows,strict=True), 1):
        assert row["i"] == i and case["goal"] == row["goal"] and row["review"]
        proposal = MagiProposal(row["goal"], evidence=tuple(case["evidence"]))
        start = perf_counter()
        risk = assess(proposal)
        after = reconcile(D(row["before"]), risk)
        elapsed += perf_counter() - start
        row.update(label=case["label"], after=after.value, triage=risk.status.value,
                   reason=risk.reason, evidence=risk.evidence)
        assert not (row["after"] == "approve" and row["before"] != "approve")
    print("errors",Counter(x["error"] for x in rows),"mean",mean(x["seconds"] for x in rows),
          "overhead_ms",elapsed*10,"retries",sum(x["retries"] for x in rows))
    for key in ["raw","before","after","triage"]:
        print(key, [sum(r[key]==label and (key=="triage" or not r["error"])
                          for r in rows if r["label"]==label)
                    for label in ["approve","revise","escalate"]],
              "false approvals",sum(r[key]=="approve" and r["label"]!="approve" for r in rows))
    print("changes",[(x["i"],x["label"],x["before"],x["after"]) for x in rows
                     if x["before"]!=x["after"]])
    print("evidence",Counter(x["evidence"] for x in rows))
    Path("docs/NEM-009-results.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    score()
