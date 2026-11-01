"""Retrain the model using real user feedback.  Usage: python retrain_with_feedback.py [--min 50] [--out model.joblib]
Helpful (thumbs-up) feedback rows become extra training examples (x5 weight). Refuses to run with too little feedback."""
import os, sys, json, sqlite3, argparse, joblib, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import train_model as T
from currency import COUNTRIES
HERE = os.path.dirname(os.path.abspath(__file__))
def feedback_frame(db_path):
    c = sqlite3.connect(db_path); c.row_factory = sqlite3.Row; rows = []
    for r in c.execute("SELECT category, inputs FROM feedback WHERE helpful=1"):
        i = json.loads(r["inputs"] or "{}")
        if not i or i.get("country") not in COUNTRIES: continue
        rows.append({"height": i["height"], "weight": i["weight"], "experience": i["experience"], "budget": i["budget"] / COUNTRIES[i["country"]]["per_usd"],
                     "use": i["use"], "style": i["style"], "country": i["country"], "category": r["category"]})
    return pd.DataFrame(rows, columns=T.FEATURES + ["category"])
def retrain(db_path, base_csv, out_model, minimum=50, weight=5):
    fb = feedback_frame(db_path)
    if len(fb) < minimum: raise SystemExit(f"Only {len(fb)} helpful feedback rows (need {minimum}). Collect more before retraining.")
    base = pd.read_csv(base_csv); tr, te = train_test_split(base, test_size=.2, stratify=base.category, random_state=1)
    full = pd.concat([tr] + [fb] * weight, ignore_index=True)
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=.08, random_state=1).fit(T.prep(full.drop(columns="category")), full.category)
    acc = accuracy_score(te.category, m.predict(T.prep(te.drop(columns="category"))))
    joblib.dump(m, out_model); return {"feedback_rows": len(fb), "synthetic_test_accuracy": round(acc, 4), "saved_to": out_model}
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--min", type=int, default=50); ap.add_argument("--db", default=os.path.join(HERE, "motomatch.db"))
    ap.add_argument("--out", default=os.path.join(HERE, "model.joblib")); a = ap.parse_args()
    print(retrain(a.db, os.path.join(HERE, "rider_dataset.csv"), a.out, a.min))
