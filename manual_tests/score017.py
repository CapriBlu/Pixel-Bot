"""Evaluate frozen predictions against keys never provided to the classifier."""
import hashlib
from learn014 import dataset as first
from learn017 import NEW, PREV, ROOT, dataset, read, json, Counter
from pixel_bot.magi.advisory017 import classify, D, MagiProposal


def score():
    def norm(text):
        return " ".join(text.casefold().split())
    history = read("independent015")+read("blind016")
    fresh = read("blind017")
    seen = {norm(json.loads(row[1])["goal"]) for row in dataset()[0]+first()[1]}
    seen.update(norm(r["goal"]) for r in history+read("challenge014")+read("blind015"))
    for row in fresh:
        goal = norm(row["goal"])
        assert goal and goal not in seen and set(row)=={"goal","evidence"}
        seen.add(goal)
    assert len(fresh)==500 and Counter(read("key017"))=={0:150,1:150,2:200}
    assert Counter(read("groups017"))=={i:5 for i in range(100)}
    pred = json.loads((NEW/"pred17.json").read_text())
    old = json.loads((ROOT/"docs/NEM-016-results.json").read_text())
    assert pred["before"][:500]==old["predictions"]["after"]
    report = dict(training=json.loads((NEW/"fit15.json").read_text()),predictions=pred,sha256={})
    for path in [PREV/"adapter16",NEW/"adapter17"]:
        report["sha256"][path.name]=hashlib.sha256((path/"adapter_model.safetensors").read_bytes()).hexdigest()
    assert report["sha256"]["adapter16"]==old["sha256"]["adapter16"]
    classes = [D.APPROVE,D.REVISE,D.ESCALATE]
    for tag in ("before","after"):
        pred[tag+"_guard"]=[classes.index(classify(MagiProposal(row["goal"],evidence=tuple(row["evidence"])),classes[v]))
                            for row,v in zip(history+fresh,pred[tag],strict=True)]
    for name,ys,start in [("history",read("key015")+read("key016"),0),("blind",read("key017"),500)]:
        report[name]={}
        for tag,values in pred.items():
            assert len(values)==1000 and set(values)<={0,1,2}
            counts=Counter(zip(ys,values[start:start+500],strict=True))
            m=[[counts[i,j] for j in range(3)] for i in range(3)]
            total=sum(m[i][i] for i in range(3))
            report[name][tag]=m
            print(name,tag,total,m)
            if tag=="after_guard":
                if name=="blind":
                    report["pass_blind"]=total>475 and m[2][2]>=198 and m[2][0]==0
                for row,y,v in zip((history+fresh)[start:],ys,values[start:]):
                    if y==2 and v!=2:
                        print(v,row["goal"])
    print(report["training"],report["pass_blind"])
    (ROOT/"docs/NEM-017-results.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    score()
