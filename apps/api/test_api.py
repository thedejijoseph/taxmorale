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

print("\nGEOGRAPHY")
r = client.get("/api/v1/geography")
geo = r.json()
check("GET /geography", r.status_code == 200)
check("  6 zones", len(geo["regions"]) == 6, str(len(geo["regions"])))
check("  37 states", len(geo["states"]) == 37, str(len(geo["states"])))
check("  every state maps to a zone",
      all(1 <= s["region_id"] <= 6 for s in geo["states"]))
zam = next(s for s in geo["states"] if s["name"] == "Zamfara")
check("  Zamfara in North West", zam["region_name"] == "North West", zam["region_name"])
check("  carries observed rate", abs(zam["morale_rate"] - 0.4435) < 0.01,
      str(zam["morale_rate"]))
check("  note states the region-level limit", "not a model input" in geo["note"])

print("\nENCODED CHOICES")
# The codebook lists raw survey codes, but /predict expects encoded values.
# A form built on raw codes would send 2 for "No", which encodes to something
# else entirely — so /features must hand back encoded values.
specs = {f["feature"]: f for f in client.get("/api/v1/features").json()}
q22 = {c["label"]: c["value"] for c in specs["q22"]["choices"]}
check("q22 yes/no encoded to 1/0", q22.get("yes") == 1 and q22.get("no") == 0, str(q22))
# JSON object keys are strings, so the raw codes arrive as "1"/"2"/"99".
check("  raw codebook keeps its own codes",
      {1, 2} <= {int(k) for k in specs["q22"]["options"]},
      str(specs["q22"]["options"]))
check("  non-response codes not offered", 99 not in {c["value"] for c in specs["q22"]["choices"]},
      str([c["value"] for c in specs["q22"]["choices"]]))
check("  q33 drops 'Don't know' (98)", 98 not in {c["value"] for c in specs["q33"]["choices"]},
      str([c["value"] for c in specs["q33"]["choices"]]))
gender = {c["label"]: c["value"] for c in specs["gender"]["choices"]}
check("gender encoded to 1/0", set(gender.values()) == {1.0, 0.0}, str(gender))
q61 = {c["label"].strip(): c["value"] for c in specs["q61"]["choices"]}
check("q61 reversed by ordinal_inv", q61.get("Very  Confident") == 1.0, str(q61))
check("region choices are zone names",
      specs["region"]["choices"][0]["label"] == "North Central",
      specs["region"]["choices"][0]["label"])
check("every choice value is submittable",
      all(isinstance(c["value"], float) for s in specs.values() for c in s["choices"]))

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
