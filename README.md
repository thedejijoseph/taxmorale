# taxmorale

Public release layer for *A Machine Learning Approach to Predicting Tax Morale*
(Deji Joseph, PGD Computer Science, University of Abuja).

Serves the trained model, its evaluation results, the survey codebook, and
aggregate compliance patterns from the NESG Nigeria Tax and Subsidy Perception
Survey (2018–2019).

> **Research output, not a production decision tool.** The model predicts a
> self-reported *attitude* toward tax evasion, not observed compliance
> behaviour. Probabilities are uncalibrated and no fairness audit has been
> performed. It must not be used to make decisions about individuals.

## Layout

```
taxmorale/
├── apps/
│   ├── api/     FastAPI service — /api, and serves the built frontend
│   └── web/     Vite + React app — / (model card) and /insights
├── model/v1/    versioned artifact bundle, vendored from pgd-project
└── Dockerfile   single image: builds the web app, runs the API
```

## Surfaces

| Path           | What it is                                                                 |
| -------------- | -------------------------------------------------------------------------- |
| `/`          | Model card — what the model is, how it was trained, what it cannot do     |
| `/insights`  | Interactive explorer of observed compliance patterns                       |
| `/api/v1/…` | Public API ([reference](/api/docs))                                         |
| `/ask`       | Natural-language query widget —**future work, not in this release** |

A static billboard at `thedejijoseph.github.io/taxmorale` points here and stays
up independently.

## The model bundle

`model/v1/` is built by `pgd-project`'s `export_artifacts.py` and vendored in
whole. This repo never retrains, recomputes a metric, or re-derives a feature —
if a number is wrong it is fixed upstream and a new bundle version is committed
here.

To update:

```bash
# in pgd-project
uv run python export_artifacts.py --version v2
uv run python export_artifacts.py --verify        # must pass before vendoring
cp -R artifacts/v2 ../taxmorale/model/v2
```

Then set `TAXMORALE_BUNDLE_VERSION=v2`. Keep old versions in place so a
deployment can be rolled back without rebuilding.

## Development

```bash
./dev.sh            # run the app → http://localhost:2000
./dev.sh --setup    # install dependencies and exit
```

Requires `uv`, Node 20+, and `caddy` (`brew install caddy`). Dependencies are
installed on first run; Ctrl-C stops everything.

Three processes, one entry point:

| Process | Port | Role |
| --- | --- | --- |
| `caddy` | **2000** | routes `/api` to the API, everything else to Vite |
| `uvicorn --reload` | 2001 | the API |
| `vite` | 2002 | the frontend, hot reload |

The 2000–2002 block is chosen to stay out of the way: unlike 3000, 5173 or 8000,
it is rarely already taken by another dev server.

**Browse the proxy port.** It reproduces production's single origin, where one
process serves both — so the app's bare `/api/...` paths, SPA deep links and the
absence of CORS all behave here as they will deployed. Reaching the services
directly works but is not the shape the app expects.

Ports are overridable: `PROXY_PORT=4000 API_PORT=9000 ./dev.sh`.

`Caddyfile` is for this local setup only. The deployment has no proxy of its
own — Traefik routes the hostname to the container, and uvicorn serves the built
frontend from the same process as the API.

Running the pieces by hand, if you prefer:

```bash
cd apps/api && uv run uvicorn taxmorale_api.main:app --reload --port 2001
uv run python test_api.py        # exercises every route in-process
cd apps/web && npm run dev
```

## Deployment

One container, one origin. The image builds the frontend and serves it from the
same process as the API, so `/`, `/insights` and `/api` share an origin and no
CORS configuration exists anywhere.

```bash
docker build -t taxmorale .
docker run -p 8000:8000 taxmorale
```

The container knows nothing about the domain or TLS. It listens on `$PORT`
(default `8000`) and **Traefik, managed by Dokploy, terminates TLS and routes
the hostname to it**. Point the Dokploy service at this repo; the git push
triggers the build.

There is no reverse proxy in this repo, and none is needed: one uvicorn process
serves the frontend and the API together, so Traefik routes straight to it. If
the two are ever split into separate services, that is the point to reintroduce
a proxy for path routing.

| Variable                     | Default        | Purpose                 |
| ---------------------------- | -------------- | ----------------------- |
| `PORT`                     | `8000`       | Port the app listens on |
| `TAXMORALE_MODEL_ROOT`     | `/app/model` | Where bundles live      |
| `TAXMORALE_BUNDLE_VERSION` | `v1`         | Which bundle to serve   |

## Licence and attribution

Code, trained model, and derived outputs: **MIT** (see `LICENSE`) — free to use,
modify, and redistribute.

The underlying survey data keeps its own open-access research terms, whose
primary restriction is **attribution**. If you use this data or the derived
files in `model/*/data/`, you must cite:

> McCulloch, N., & Moerenhout, T. (2019). *Nigeria Tax and Subsidy Perception
> Survey Dataset* [Data set]. Nigerian Economic Summit Group (NESG) and
> International Centre for Tax and Development (ICTD), funded by the Bill &
> Melinda Gates Foundation. https://www.ictd.ac/datasets/

Citing this repository alone does not satisfy that requirement. Full detail,
including exactly what is redistributed here, is in `DATA-LICENCE.md`.
