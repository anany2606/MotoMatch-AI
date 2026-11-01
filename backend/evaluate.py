"""Honest evaluation -> evaluation.json (shown in the app's Insights tab). Run: python evaluate.py"""
import os, json, time, numpy as np, pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, top_k_accuracy_score
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.dummy import DummyClassifier
import train_model as T, engine
from currency import COUNTRIES
HERE = os.path.dirname(os.path.abspath(__file__))
def constraint_check(n=400, seed=5):
    g = np.random.default_rng(seed); viol = empty = infeasible = 0; t0 = time.time()
    for _ in range(n):
        cty = g.choice(["IN", "US"]); B = COUNTRIES[cty]["budget"]
        j = dict(country=cty, height=g.integers(150, 195), weight=g.integers(45, 110), experience=int(g.integers(0, 15)), budget=float(np.exp(g.uniform(np.log(B["min"]), np.log(B["max"])))),
                 use=g.choice(T.USES), style=g.choice(T.STYLES), pillion=bool(g.integers(0, 2)), road=g.choice(["city", "highway", "hills"]), license=g.choice(["any", "gearless", "geared"]), powertrain=g.choice(["any", "petrol", "electric"]))
        inp = engine.clean_profile(j); bikes, _ = engine.recommend(inp)
        if not bikes:
            if engine.diagnose(inp)[0]: empty += 1      # a valid bike existed but we returned nothing: a real failure
            else: infeasible += 1                       # nothing in the catalogue matches (e.g. USA has no scooters): explained to the user
            continue
        for b in bikes:
            bad = b["price"] > inp["budget"] * 1.1 + 1e-6 or (inp["experience"] < 2 and (b["cc"] > 700 or b["hp"] > 75)) or (inp["experience"] < 5 and b["hp"] > 125) \
                  or (inp["license"] == "gearless" and b["type"] != "Scooter") or (inp["powertrain"] == "electric" and b["fuel"] != "Electric") or (inp["powertrain"] == "petrol" and b["fuel"] != "Petrol")
            viol += bad
    return {"riders_tested": n, "no_bike_exists_for_filters": infeasible, "failures_bike_existed_but_none_returned": empty, "constraint_violations": int(viol), "avg_ms_per_request": round((time.time() - t0) / n * 1000, 1)}
def main():
    d = pd.read_csv(os.path.join(HERE, "rider_dataset.csv")); X, y = T.prep(d.drop(columns="category")), d.category
    Xtr, Xte, ytr, yte, dtr, dte = train_test_split(X, y, d, test_size=.2, stratify=y, random_state=1)
    m = engine.get_model(); pred = m.predict(Xte); cls = list(m.classes_)
    fresh = T.make(5000, seed=99); fp = m.predict(T.prep(fresh.drop(columns="category")))
    rule_acc = accuracy_score(yte, dte.apply(T.label, axis=1))
    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(Xtr, ytr); dm = DummyClassifier(strategy="most_frequent").fit(Xtr, ytr)
    out = {"available": True, "generated": time.strftime("%Y-%m-%d"), "train_rows": int(len(Xtr)), "test_rows": int(len(Xte)),
           "model": {"accuracy": round(accuracy_score(yte, pred), 4), "macro_f1": round(f1_score(yte, pred, average="macro"), 4), "top3_accuracy": round(top_k_accuracy_score(yte, m.predict_proba(Xte), k=3, labels=cls), 4),
                     "fresh_data_accuracy": round(accuracy_score(fresh.category, fp), 4)},
           "baselines": {"always_most_common_class": round(accuracy_score(yte, dm.predict(Xte)), 4), "logistic_regression": round(accuracy_score(yte, lr.predict(Xte)), 4), "expert_rules_vs_noisy_labels": round(rule_acc, 4)},
           "by_country": {c: round(accuracy_score(yte[dte.country == c], pred[(dte.country == c).values]), 4) for c in T.CTYS},
           "classes": cls, "confusion_matrix": confusion_matrix(yte, pred, labels=cls).tolist(), "constraints": constraint_check(),
           "caveat": "Rider labels come from the same expert rules the model learned (plus 3% noise), so these scores show how well the model reproduces those rules, not real-world rider satisfaction. Real accuracy needs user feedback (use the thumbs buttons, then run retrain_with_feedback.py)."}
    json.dump(out, open(os.path.join(HERE, "evaluation.json"), "w"), indent=1); return out
if __name__ == "__main__":
    o = main(); print(json.dumps({k: o[k] for k in ("model", "baselines", "by_country", "constraints")}, indent=1))
