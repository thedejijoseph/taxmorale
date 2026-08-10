"""
taxmorale public API.

Serves the model, its evaluation results, the survey codebook, and aggregate
compliance patterns from a versioned bundle built by pgd-project.

This process serves both the API and the built frontend, so /, /insights and
/api are same-origin by construction and no CORS configuration is required or
wanted. Traefik terminates TLS and routes the hostname here.
"""

from __future__ import annotations

import logging
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .bundle import bundle
from .schemas import (Choice, Contribution, FeatureSpec, PredictRequest,
                      PredictResponse, SummaryGroup, band_for)

DISCLAIMER = (
    "Exploratory research output. Predicts self-reported attitude toward tax "
    "evasion, not observed compliance behaviour. Probabilities are uncalibrated "
    "and the model has not been audited for fairness across regions, gender, or "
    "education. Not suitable for decisions about individuals."
)

app = FastAPI(
    title="taxmorale API",
    version=bundle.version,
    description=(
        "Public API for the NESG Nigeria tax morale model. "
        f"Serving bundle {bundle.version} "
        f"({bundle.manifest['served_model']['name']})."
    ),
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

V1 = "/api/v1"

# Human-readable values for features whose encoding is not self-describing.
REGION_LABELS = {1: "North Central", 2: "South East", 3: "South South",
                 4: "South West", 5: "North West", 6: "North East"}
BINARY_LABELS = {"gender": {1: "Male", 0: "Female"},
                 "urbanization": {1: "Urban", 0: "Rural"}}


def _label_value(feature: str, value: float) -> str:
    if pd.isna(value):
        return "Not stated"
    ivalue = int(value)
    if feature == "region":
        return REGION_LABELS.get(ivalue, str(ivalue))
    if feature in BINARY_LABELS:
        return BINARY_LABELS[feature].get(ivalue, str(ivalue))
    entry = bundle.describe(feature)
    if entry and entry["options"]:
        return entry["options"].get(str(ivalue), str(ivalue))
    return str(ivalue)


def _wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """
    Wilson score interval.

    Preferred over the normal approximation because several filtered cells are
    small and have proportions near 1, where the normal interval overruns.
    """
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


# ── metadata ─────────────────────────────────────────────────────────────────

@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "bundle": bundle.version}


@app.get(f"{V1}/model-info", tags=["meta"])
def model_info():
    m = bundle.manifest
    return {
        "bundle_version": m["bundle_version"],
        "generated_at": m["generated_at"],
        "source_git_sha": m["git_sha"],
        "served_model": m["served_model"],
        "best_model": m["best_model"],
        "dataset": m["dataset"],
        "split": m["split"],
        "packages": m["packages"],
        "provenance_note": m["provenance_note"],
        "disclaimer": DISCLAIMER,
    }


@app.get(f"{V1}/results/models", tags=["results"])
def results_models():
    return JSONResponse(bundle.results.to_dict(orient="records"))


@app.get(f"{V1}/features/importance", tags=["results"])
def feature_importance(limit: int = Query(20, ge=1, le=62)):
    df = bundle.importances.head(limit)
    return JSONResponse(df.to_dict(orient="records"))


@app.get(f"{V1}/features", response_model=list[FeatureSpec], tags=["results"])
def features():
    """Every model input, with codebook text and accepted values — backs the form."""
    imp = bundle.importances.set_index("feature")
    out = []
    for name in bundle.feature_names:
        entry = bundle.describe(name) or {"question": "", "options": {},
                                          "short_label": name}
        row = imp.loc[name] if name in imp.index else None
        out.append(FeatureSpec(
            feature=name,
            label=entry.get("short_label", name),
            question=entry.get("question", ""),
            options={int(k): v for k, v in entry.get("options", {}).items()},
            choices=[Choice(**c) for c in bundle.choices_for(name)],
            median=float(bundle.medians[bundle.index_of(name)]),
            importance=float(row["importance"]) if row is not None else 0.0,
            importance_rank=(int(imp.index.get_loc(name)) + 1
                             if name in imp.index else 0),
        ))
    return out


@app.get(f"{V1}/geography", tags=["results"])
def geography():
    """
    States and zones, with observed morale rates.

    State is not a model input: it selects the zone the model is given. Two
    states in the same zone with identical answers get identical predictions.
    """
    return bundle.geography


@app.get(f"{V1}/codebook", tags=["codebook"])
def codebook_index():
    return sorted(bundle.codebook)


@app.get(f"{V1}/codebook/{{variable}}", tags=["codebook"])
def codebook_entry(variable: str):
    entry = bundle.describe(variable)
    if entry is None:
        raise HTTPException(404, f"No codebook entry for '{variable}'")
    return entry


# ── aggregates ───────────────────────────────────────────────────────────────

@app.get(f"{V1}/data/summary", response_model=list[SummaryGroup], tags=["data"])
def data_summary(
    by: str = Query("region", description="feature to group by"),
    region: int | None = None,
    gender: int | None = None,
    q7: int | None = None,
    urbanization: int | None = None,
    min_n: int = Query(30, ge=1, description="drop groups smaller than this"),
):
    """
    Observed tax morale rate by group, with Wilson confidence intervals.

    Computed from the row-level encoded responses, before imputation — groups
    reflect respondents who actually answered, not median-filled stand-ins.
    """
    if by not in bundle.feature_names:
        raise HTTPException(400, f"Cannot group by unknown feature '{by}'")

    df = bundle.respondents
    for column, value in (("region", region), ("gender", gender),
                          ("q7", q7), ("urbanization", urbanization)):
        if value is not None:
            df = df[df[column] == value]

    df = df.dropna(subset=[by])
    if df.empty:
        return []

    out: list[SummaryGroup] = []
    for value, group in df.groupby(by):
        n = int(len(group))
        if n < min_n:
            continue
        successes = int(group["tax_morale"].sum())
        low, high = _wilson(successes, n)
        out.append(SummaryGroup(
            value=float(value),
            label=_label_value(by, value),
            morale_rate=round(successes / n, 4),
            n=n,
            ci_low=round(low, 4),
            ci_high=round(high, 4),
        ))
    return out


@app.get(f"{V1}/data/overview", tags=["data"])
def data_overview():
    df = bundle.respondents
    return {
        "respondents": int(len(df)),
        "high_morale": int(df["tax_morale"].sum()),
        "low_morale": int((df["tax_morale"] == 0).sum()),
        "morale_rate": round(float(df["tax_morale"].mean()), 4),
        "features": len(bundle.feature_names),
    }


@app.get(f"{V1}/figures", tags=["data"])
def figures_index():
    return sorted(p.name for p in bundle.figures_dir.glob("*.png"))


@app.get(f"{V1}/figures/{{name}}", tags=["data"])
def figure(name: str):
    # Resolve and confine to the figures directory: `name` is user input and
    # must not be able to escape via traversal.
    path = (bundle.figures_dir / name).resolve()
    if not path.is_file() or bundle.figures_dir.resolve() not in path.parents:
        raise HTTPException(404, f"No figure '{name}'")
    return FileResponse(path, media_type="image/png")


# ── prediction ───────────────────────────────────────────────────────────────

@app.post(f"{V1}/predict", response_model=PredictResponse, tags=["predict"])
def predict(request: PredictRequest):
    supplied = {k: v for k, v in request.responses.items() if v is not None}
    result = bundle.predict(supplied)

    imp = bundle.importances.set_index("feature")
    contributors = [
        Contribution(
            feature=row.Index,
            label=row.label,
            importance=float(row.importance),
            supplied=row.Index in supplied,
        )
        for row in imp.head(10).itertuples()
    ]

    p_low = result["low_morale_probability"]
    return PredictResponse(
        low_morale_probability=p_low,
        high_morale_probability=result["high_morale_probability"],
        predicted_class=result["predicted_class"],
        predicted_label=("high morale" if result["predicted_class"] == 1
                         else "low morale"),
        risk_band=band_for(p_low),
        features_supplied=len(supplied),
        features_defaulted=len(bundle.feature_names) - len(supplied),
        top_contributors=contributors,
        model_version=bundle.version,
        disclaimer=DISCLAIMER,
    )


# ── static frontend ──────────────────────────────────────────────────────────
# Mounted last so it never shadows an API route. Absent in local API-only dev.

# Resolved from the source tree for local development. That path is wrong once
# the package is pip-installed — it then lives in site-packages, nowhere near
# the repo — so the container sets TAXMORALE_WEB_DIST explicitly. Getting this
# wrong is silent: the mount is skipped and every non-API path 404s as JSON.
_DEFAULT_WEB_DIST = Path(__file__).resolve().parents[3] / "apps" / "web" / "dist"
_WEB_DIST = Path(os.environ.get("TAXMORALE_WEB_DIST", _DEFAULT_WEB_DIST))

if not _WEB_DIST.is_dir():
    logging.getLogger("uvicorn.error").warning(
        "No frontend build at %s — serving the API only. Run `npm run build` in "
        "apps/web, or set TAXMORALE_WEB_DIST to the built directory.", _WEB_DIST
    )

if _WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=_WEB_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        """
        Serve the SPA shell for client-side routes.

        Registered last, so every API route above wins on match. Without this,
        a direct load or refresh of /insights 404s: the router only exists once
        index.html has booted, and there is no /insights/index.html on disk.
        """
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")

        # Serve real files that happen to sit at the root (favicon, robots.txt).
        candidate = (_WEB_DIST / full_path).resolve()
        if (full_path and candidate.is_file()
                and _WEB_DIST.resolve() in candidate.parents):
            return FileResponse(candidate)

        return FileResponse(_WEB_DIST / "index.html")
