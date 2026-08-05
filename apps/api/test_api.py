"""
End-to-end exercise of every API route, in-process via TestClient.

Run with:  uv run python test_api.py
"""

import json

from fastapi.testclient import TestClient

from taxmorale_api.bundle import bundle
from taxmorale_api.main import app

client = TestClient(app)
failures = []


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"  {status}  {name}" + (f"  — {detail}" if detail else ""))
    if not condition:
        failures.append(name)


print(f"bundle {bundle.version}: {bundle.manifest['served_model']['name']}, "
      f"{len(bundle.feature_names)} features\n")

print("META")
r = client.get("/api/health")
check("GET /api/health", r.status_code == 200 and r.json()["status"] == "ok")

r = client.get("/api/v1/model-info")
info = r.json()
check("GET /model-info", r.status_code == 200)
check("  served model is GB", info["served_model"]["name"] == "Gradient Boosting",
      info["served_model"]["name"])
check("  carries disclaimer", "uncalibrated" in info["disclaimer"])

print("\nRESULTS")
r = client.get("/api/v1/results/models")
rows = r.json()
check("GET /results/models", r.status_code == 200 and len(rows) == 4)
gb = next(x for x in rows if x["Model"] == "Gradient Boosting")
check("  GB accuracy 0.8191", abs(gb["Accuracy"] - 0.8191) < 1e-6, str(gb["Accuracy"]))

r = client.get("/api/v1/features/importance?limit=5")
imp = r.json()
check("GET /features/importance", r.status_code == 200 and len(imp) == 5)
check("  top feature is q33", imp[0]["feature"] == "q33", imp[0]["feature"])
check("  label from codebook", imp[0]["label"] == "Expected Penalty for Evasion",
      imp[0]["label"])

r = client.get("/api/v1/features")
feats = r.json()
check("GET /features", r.status_code == 200 and len(feats) == 62, str(len(feats)))
q33 = next(f for f in feats if f["feature"] == "q33")
check("  q33 has options", len(q33["options"]) >= 4, str(q33["options"]))
check("  q33 question from codebook", "Penalty" in q33["question"], q33["question"])

print("\nCODEBOOK")
r = client.get("/api/v1/codebook/q28a")
cb = r.json()
check("GET /codebook/q28a", r.status_code == 200)
check("  correct (not mislabelled) text", "finding out" in cb["question"].lower(),
      cb["question"][:60])
check("GET /codebook/nonsense 404", client.get("/api/v1/codebook/nonsense").status_code == 404)

print("\nDATA")
r = client.get("/api/v1/data/overview")
ov = r.json()
check("GET /data/overview", r.status_code == 200)
check("  15,043 respondents", ov["respondents"] == 15043, str(ov["respondents"]))
check("  morale rate 0.737", abs(ov["morale_rate"] - 0.737) < 0.001, str(ov["morale_rate"]))

r = client.get("/api/v1/data/summary?by=region")
groups = r.json()
check("GET /data/summary?by=region", r.status_code == 200)
check("  all 6 zones present", len(groups) == 6, str(len(groups)))
sw = next(g for g in groups if g["label"] == "South West")
se = next(g for g in groups if g["label"] == "South East")
check("  South West lowest at 0.640", abs(sw["morale_rate"] - 0.640) < 0.001,
      str(sw["morale_rate"]))
check("  South East highest at 0.791", abs(se["morale_rate"] - 0.791) < 0.001,
      str(se["morale_rate"]))
check("  CI brackets the rate", sw["ci_low"] < sw["morale_rate"] < sw["ci_high"],
      f'{sw["ci_low"]}..{sw["ci_high"]}')

r = client.get("/api/v1/data/summary?by=q7&region=4")
check("GET /data/summary filtered", r.status_code == 200 and len(r.json()) > 0)
check("GET /data/summary bad feature 400",
      client.get("/api/v1/data/summary?by=nope").status_code == 400)

r = client.get("/api/v1/figures")
figs = r.json()
check("GET /figures", r.status_code == 200 and len(figs) == 7, str(len(figs)))
r = client.get(f"/api/v1/figures/{figs[0]}")
check("GET /figures/{name}", r.status_code == 200 and r.headers["content-type"] == "image/png")
check("  traversal blocked",
      client.get("/api/v1/figures/..%2F..%2Fmanifest.json").status_code == 404)

print("\nPREDICT")
r = client.post("/api/v1/predict", json={"responses": {}})
base = r.json()
check("POST /predict (all defaults)", r.status_code == 200)
check("  probabilities sum to 1",
      abs(base["low_morale_probability"] + base["high_morale_probability"] - 1) < 1e-3)
check("  62 defaulted", base["features_defaulted"] == 62, str(base["features_defaulted"]))

# q33 is the dominant predictor: "no penalty expected" should raise low-morale risk
# relative to "a large penalty".
low_pen = client.post("/api/v1/predict", json={"responses": {"q33": 1}}).json()
high_pen = client.post("/api/v1/predict", json={"responses": {"q33": 4}}).json()
check("  q33 moves the prediction the expected way",
      low_pen["low_morale_probability"] > high_pen["low_morale_probability"],
      f'no-penalty={low_pen["low_morale_probability"]} vs '
      f'large-penalty={high_pen["low_morale_probability"]}')
check("  supplied/defaulted counted", low_pen["features_supplied"] == 1
      and low_pen["features_defaulted"] == 61)
check("  band assigned", low_pen["risk_band"] in {"low", "moderate", "elevated", "high"},
      low_pen["risk_band"])
check("  contributors returned", len(low_pen["top_contributors"]) == 10)
check("  supplied flag set on q33",
      next(c for c in low_pen["top_contributors"] if c["feature"] == "q33")["supplied"])

r = client.post("/api/v1/predict", json={"responses": {"not_a_feature": 1}})
check("POST /predict rejects unknown feature", r.status_code == 422)

print("\nOPENAPI")
r = client.get("/api/openapi.json")
check("GET /api/openapi.json", r.status_code == 200)
paths = r.json()["paths"]
check("  documents all v1 routes", len([p for p in paths if p.startswith("/api/v1")]) >= 10,
      str(len(paths)))

print()
if failures:
    print(f"{len(failures)} FAILED: {', '.join(failures)}")
    raise SystemExit(1)
print("ALL CHECKS PASSED")
