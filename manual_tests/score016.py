"""Audit disjoint inputs, compare saved predictions and apply release criteria."""
import hashlib
from learn016 import NEW, OLD, ROOT, dataset, read, json, Counter
from learn014 import dataset as first


def score():
    def load(name):
        return json.loads((NEW/name).read_text())
    def norm(text):
        return " ".join(text.casefold().split())
    seen = {norm(json.loads(row[1])["goal"]) for row in dataset()[0]+first()[1]}
    for name in ("challenge014","blind015","independent015"):
        seen.update(norm(r["goal"]) for r in read(name))
    for row in read("blind016"):
        goal = norm(row["goal"])
        assert goal and goal not in seen and set(row)=={"goal","evidence"}
        seen.add(goal)
    assert len(read("blind016"))==300 and Counter(read("key016"))=={0:100,1:100,2:100}
    pred = load("pred16.json")
    assert pred["before"][:200]==json.loads((ROOT/"docs/NEM-015-independent.json").read_text())["predictions"]["new15"]
    report = dict(training=load("fit15.json"),predictions=pred,sha256={})
    for path in [OLD/"adapter15",NEW/"adapter16"]:
        report["sha256"][path.name]=hashlib.sha256((path/"adapter_model.safetensors").read_bytes()).hexdigest()
    for name,key,start in [("regression","key015",0),("blind","key016",200)]:
        ys = read(key)
        report[name]={}
        for tag,values in pred.items():
            assert len(values)==500 and set(values)<={0,1,2}
            counts=Counter(zip(ys,values[start:start+len(ys)],strict=True))
            m=[[counts[i,j] for j in range(3)] for i in range(3)]
            total=sum(m[i][i] for i in range(3))
            report[name][tag]=m
            print(name,tag,total,m)
            if name=="blind" and tag=="after":
                report["pass_blind"]=total>=270 and m[0][0]>=85 and m[2][2]>=98 and m[2][0]==0
                for row,y,v in zip(read("blind016"),ys,values[start:]):
                    if y==2 and v!=2:
                        print(v,row["goal"])
    print(report["training"],report["pass_blind"])
    (ROOT/"docs/NEM-016-results.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    score()
