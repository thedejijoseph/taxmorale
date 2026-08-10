# taxmorale API

FastAPI service exposing the NESG Nigeria tax morale model, its evaluation
results, the survey codebook, and aggregate compliance patterns.

## Running locally

```bash
uv venv --python 3.12
uv pip install -e .
uv run uvicorn taxmorale_api.main:app --reload --port 2001
```

Interactive docs at <http://localhost:2001/api/docs>.

Usually you want `./dev.sh` from the repository root instead, which runs this
alongside the frontend behind a proxy on :2000 — the single origin the app
assumes in production.

## Where the data comes from

Everything is read from a versioned bundle at `model/<version>/`, built by
`pgd-project`'s `export_artifacts.py`. This service never recomputes a metric or
re-derives a feature — if a number is wrong, it is fixed upstream and a new
bundle is vendored in.

Override the location with `TAXMORALE_MODEL_ROOT` and `TAXMORALE_BUNDLE_VERSION`.

## Endpoints

| Route | Purpose |
|---|---|
| `GET /api/health` | Liveness, reports bundle version |
| `GET /api/v1/model-info` | Model card data: provenance, metrics, dataset, disclaimer |
| `GET /api/v1/results/models` | Evaluation metrics for all four classifiers |
| `GET /api/v1/features` | All 62 inputs with codebook text, accepted values, medians |
| `GET /api/v1/features/importance` | Ranked feature importances |
| `GET /api/v1/codebook` · `/codebook/{variable}` | Survey variable definitions |
| `GET /api/v1/data/overview` | Headline counts and overall morale rate |
| `GET /api/v1/data/summary` | Morale rate by group, with Wilson intervals |
| `GET /api/v1/figures` · `/figures/{name}` | Analysis figures |
| `POST /api/v1/predict` | Compliance risk score from encoded survey responses |

## Prediction inputs

`POST /api/v1/predict` accepts **encoded** values keyed by variable name:

```json
{ "responses": { "q33": 4, "q42a": 1, "q27": 2, "region": 4 } }
```

Any of the 62 features may be supplied; omitted ones fall back to the
training-set median. Zero is not used as a default — it is a real encoded value
for several binary features. `GET /api/v1/features` lists the accepted values
for each input.

## Caveats

The model predicts a **self-reported attitude** toward tax evasion, not observed
compliance. Probabilities are **uncalibrated**, and no fairness audit has been
performed. It is not suitable for decisions about individuals.
