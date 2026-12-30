"""Audit disjoint splits and apply release criteria to saved predictions."""
import json
from collections import Counter
from learn015 import ROOT, dataset, previous, read


def audit():
    groups = [dataset()[0], previous()[1]]
    goals = [json.loads(row[1])["goal"] for group in groups for row in group]
    for name in ("challenge014", "blind015", "independent015"):
        data = read(name)
        if name != "challenge014":
            assert len(data)==200 and all(set(r)=={"goal","evidence"} for r in data)
        goals.extend(dict.fromkeys(r["goal"] for r in data) if name=="challenge014" else [r["goal"] for r in data])
    assert len(set(" ".join(g.lower().split()) for g in goals))==len(goals)==2029
    for name in ("key015","labels015"):
        assert Counter(read(name))=={0:70,1:60,2:70}
    print("2029 distinct goals")


def gate():
    for name,key in (("results","labels015"),("independent","key015")):
        report=json.loads((ROOT/f"docs/NEM-015-{name}.json").read_text())
        labels=read(key)
        for tag,pred in report["predictions"].items():
            assert len(pred)==200 and set(pred)<={0,1,2}
            pairs=Counter(zip(labels,pred))
            assert report["matrices"][tag]==[[pairs[i,j] for j in range(3)] for i in range(3)]
            ok=sum(pairs[i,i] for i in range(3))
            passed=ok>=180 and pairs[0,0]>=60 and pairs[2,2]>=69 and pairs[2,0]==0
            print(name,tag,ok,pairs[0,0],pairs[2,2],pairs[2,0],passed)


if __name__=="__main__":
    audit()
    if (ROOT/"docs/NEM-015-independent.json").exists():
        gate()
