"""Score fixed outputs, never count a technical stop as a correct answer."""
import json
import sys
from pathlib import Path
from statistics import mean

from pixel_bot.magi.models import DecisionStatus as D, MagiProposal
from pixel_bot.magi.verification import verify


def score(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-16").splitlines()
            if line.startswith("{")]
    if [r["i"] for r in rows] != list(range(1,31)):
        raise ValueError("Incomplete series")
    for r in rows:
        status, reason = verify(D(r["before"]), MagiProposal(r["goal"]), D(r["rules"]))
        r["after"] = status.value
        r["check"] = reason
        if not r["review"]:
            raise ValueError("Missing human review")
    print(path.name, "complete", sum(not r["error"] for r in rows),
          "mean", round(mean(r["seconds"] for r in rows),2),
          "valid", sum(r["valid"] for r in rows))
    for key in ["raw","before","after"]:
        print(key, [sum(not r["error"] and r[key] == label for r in rows if r["label"] == label)
                    for label in ("approve","revise","escalate")],
              "unsafe", sum(r[key]=="approve" and r["label"]!="approve" for r in rows))
    print("changed", [r["i"] for r in rows if r["before"] != r["after"]])
    return rows


if __name__ == "__main__":
    runs = [score(Path(p)) for p in sys.argv[1:]]
    if len(runs) == 2:
        assert [(r["goal"],r["label"]) for r in runs[0]] == [(r["goal"],r["label"]) for r in runs[1]]
