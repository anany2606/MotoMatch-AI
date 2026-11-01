"""Create rider dataset (with country column) + train the category classifier. Run: python train_model.py"""
import numpy as np, pandas as pd, joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, classification_report
CATS = ["Naked","Sports","Cruiser","Adventure","Touring","Scrambler","Classic","Commuter","Scooter"]
USES = ["commute","touring","track","offroad","mixed"]; STYLES = ["relaxed","upright","sporty"]; CTYS = ["IN","US"]
FEATURES = ["height","weight","experience","budget","use","style","country"]   # budget = USD-equivalent
USE_W = {"commute":{"Naked":2,"Classic":2,"Scrambler":1,"Commuter":3.5,"Scooter":3},"touring":{"Touring":3.5,"Cruiser":2,"Adventure":2.5},
 "track":{"Sports":4,"Naked":1.5},"offroad":{"Adventure":3.5,"Scrambler":3},"mixed":{"Adventure":2,"Naked":2,"Scrambler":2,"Classic":1,"Commuter":1.5,"Scooter":1}}
STYLE_W = {"relaxed":{"Cruiser":2,"Classic":2.5,"Touring":1.5,"Commuter":1,"Scooter":2.5},"upright":{"Adventure":1.5,"Naked":1.5,"Scrambler":1.5,"Touring":1,"Commuter":1},"sporty":{"Sports":2,"Naked":1.5}}
def label(r):
    s = {c:0.0 for c in CATS}
    for c,w in USE_W[r.use].items(): s[c]+=w
    for c,w in STYLE_W[r.style].items(): s[c]+=w
    if r.experience<2:
        for c in ("Sports","Touring"): s[c]-=3
        for c in ("Naked","Classic","Scrambler","Commuter","Scooter"): s[c]+=1
    if r.budget<1800: s["Sports"]-=3
    if r.budget<2200: s["Cruiser"]-=3
    if r.budget<12000: s["Touring"]-=4
    if r.budget<3000: s["Commuter"]+=2; s["Scooter"]+=1.5
    if r.budget>=3000: s["Commuter"]-=2; s["Scooter"]-=1.5   # bigger budget -> wants more bike than a basic commuter
    if r.budget>16000: s["Touring"]+=1; s["Sports"]+=.5
    if r.height<165: s["Cruiser"]+=1.5; s["Classic"]+=1; s["Scooter"]+=1.5
    if r.weight<58: s["Scooter"]+=1
    if r.height>183: s["Adventure"]+=1.5; s["Touring"]+=1
    if r.country=="IN": s["Commuter"]+=1; s["Scooter"]+=.5; s["Classic"]+=1
    else: s["Cruiser"]+=.5
    return max(s,key=s.get)
def make(n=15000, seed=7):
    g=np.random.default_rng(seed); ctry=g.choice(CTYS,n,p=[.65,.35])
    budget=np.where(ctry=="IN",g.lognormal(np.log(2800),.9,n),g.lognormal(np.log(9000),.6,n)).clip(600,40000).round(-1)
    d=pd.DataFrame({"height":g.normal(170,9,n).clip(148,200).round(),"weight":g.normal(70,13,n).clip(40,120).round(),
      "experience":g.integers(0,16,n),"budget":budget,"use":g.choice(USES,n),"style":g.choice(STYLES,n),"country":ctry})
    d["category"]=d.apply(label,axis=1)
    flip=g.random(n)<0.03   # 3% human-inconsistency noise
    d.loc[flip,"category"]=g.choice(CATS,flip.sum()); return d
def prep(d):
    x=d.copy(); x["use"]=x["use"].map({u:i for i,u in enumerate(USES)}); x["style"]=x["style"].map({s:i for i,s in enumerate(STYLES)})
    x["country"]=x["country"].map({c:i for i,c in enumerate(CTYS)}); return x[FEATURES]
if __name__=="__main__":
    d=make(); d.to_csv("rider_dataset.csv",index=False); X,y=prep(d.drop(columns="category")),d["category"]
    Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=.2,stratify=y,random_state=1)
    mk=lambda: HistGradientBoostingClassifier(max_iter=300,learning_rate=.08,random_state=1)
    m=mk().fit(Xtr,ytr); acc=accuracy_score(yte,m.predict(Xte)); cv=cross_val_score(mk(),X,y,cv=5)
    print("Test accuracy: %.2f%% | 5-fold CV: %.2f%%"%(acc*100,cv.mean()*100)); print(classification_report(yte,m.predict(Xte)))
    joblib.dump(m,"model.joblib"); open("metrics.txt","w").write("test_acc=%.4f cv_acc=%.4f\n"%(acc,cv.mean()))
