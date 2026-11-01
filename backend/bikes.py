"""Bike catalogue loader. The CSV (bikes.csv) is the single source of truth: edit it in Excel/Sheets.
price_inr / price_usd: approx ex-showroom, 0 = not sold in that market. source/last_verified show data quality.
VERIFY prices before publishing: they change often (GST, launches)."""
import os, re, pandas as pd
PATH = os.environ.get("MOTOMATCH_BIKES", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bikes.csv"))
REQUIRED = ["model","brand","type","category","fuel","cc","hp","seat_mm","weight_kg","price_inr","price_usd","mileage_kmpl","range_km","last_verified","source"]
BIKES = pd.read_csv(PATH)
_missing = [c for c in REQUIRED if c not in BIKES.columns]
if _missing: raise ValueError(f"bikes.csv is missing columns: {_missing}")
BIKES["slug"] = BIKES.model.map(lambda m: re.sub(r"[^a-z0-9]+", "-", str(m).lower()).strip("-"))
if BIKES.model.duplicated().any() or BIKES.slug.duplicated().any():
    raise ValueError("bikes.csv has duplicate model or slug rows")
