# Data licence and required attribution

The code in this repository is MIT-licensed (see `LICENSE`). **The underlying
survey data is not.** It is redistributed here under its own open-access
research terms, and those terms require attribution.

## Source

**NESG Nigeria Tax & Subsidy Perception Dataset (2018–2019)**, hosted by the
International Centre for Tax and Development (ICTD) and openly available for
academic research. It was funded by the Bill & Melinda Gates Foundation to
encourage evidence-based policy, so no commercial distribution licence is
required for academic use.

## Required citation

Any use of this data — or of the derived files in `model/*/data/` — must cite:

> McCulloch, N., & Moerenhout, T. (2019). *Nigeria Tax and Subsidy Perception
> Survey Dataset* [Data set]. Nigerian Economic Summit Group (NESG) and
> International Centre for Tax and Development (ICTD), funded by the Bill &
> Melinda Gates Foundation. https://www.ictd.ac/datasets/

Attribution is the primary restriction on this dataset. It is not optional, and
it is not satisfied by citing this repository alone.

## What is redistributed here

| File | Contents |
|---|---|
| `model/*/data/respondents.parquet` | Row-level **encoded** responses: 15,043 rows, the 62 engineered features plus the binary target. Not raw survey responses, but one row per respondent. |
| `model/*/data/codebook.json` | Variable definitions and response scales, parsed from the official NESG household codebook. |
| `model/*/data/feature_importances.csv`, `model_results.csv` | Derived model outputs. No respondent-level information. |
| `model/*/figures/*.png` | Aggregate charts. No respondent-level information. |

The raw dataset is **not** redistributed here. Obtain it from the ICTD portal.

## Scope of use

The dataset is available for **academic research**. This repository is a research
artefact published on the same basis. Nothing here is warranted as fit for
commercial or operational use, and the model in particular must not be used to
make decisions about individuals — see the model card.

## If you are reusing this work

Cite both the dataset (above) and the study built on it:

> Joseph, D. (2026). *A Machine Learning Approach to Predicting Tax Morale
> Among Nigerian Households.* Postgraduate Diploma project, Department of
> Computer Science, University of Abuja.
