# Reproducing the analysis

[Overview](../README.md) · [Tables and figures](manuscript-guide.md) · [Survey methods](../Methods/README.md) · [Prediction methods](../Prediction/README.md)

The study snapshot is tagged `review-v1`. The commands below use a POSIX shell and must be run from the repository root. The aggregate checks work with the files in this distribution. Only the full run requires authorized microdata.

## 1. Environment

The reference setup used 64-bit Linux, Python 3.12, R 4.5.0 and survey 4.4-2. See [Methods/results/software.txt](../Methods/results/software.txt) for the R session. Packages for the CPU version of XGBoost are pinned. Some operating systems may require a compatible local build.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
Rscript --vanilla -e 'library(survey); print(packageVersion("survey"))'
```

If survey is unavailable, install it and its dependencies from CRAN. Matching the reference versions is recommended when comparing numerical estimates.

## 2. Checks without participant data

```sh
Rscript --vanilla Methods/check.R Methods/results Methods/archive
python Prediction/check_predictions.py
python Figures/reproduce_figures.py --out rendered
```

The first check tests the internal consistency of 26 association specifications, including comparisons based on unrounded values. It compares 8 probabilities, 90 curve points with interval limits and 9 contrasts with the earlier estimates. The second checks the 12 archived XGBoost scores and aggregate fold diagnostics, and compares the primary XGBoost scores with their plotting inputs. See the validation.txt files. These checks evaluate numerical reproducibility on the same data. They do not constitute external validation.

The figure program produces vector PDF and PNG files. The suffix _red identifies versions with selected revised labels in red. The plotting script produces Figures 1, 2 and A1. Figure A2 was drawn in PowerPoint. Check its counts against the preprocessing log and the [participant selection table](../README.md#participant-selection).

## 3. Full run with authorized KNHANES files

Obtain the six annual health interview and examination data files under the access conditions of the [Korea Disease Control and Prevention Agency](https://knhanes.kdca.go.kr/knhanes/). Supply one CSV per year named KNHANES_2019_ALL.csv through KNHANES_2024_ALL.csv, with original field names, codes and row order. Use unfiltered annual files, including records outside the age domain. Keep participant data and intermediate files in a private folder. Replace the two absolute paths below with local directories. Use a fresh rerun folder on each execution.

```sh
set -e
RAW="/absolute/path/to/annual/files"
PRIVATE="/absolute/path/to/private/intermediates"
mkdir -p "$PRIVATE" rerun/Figures
python prepare.py "$RAW" "$PRIVATE"
Rscript --vanilla Methods/association.R "$PRIVATE/context.csv" rerun/Methods/results - "$PRIVATE/extras.csv"
Rscript --vanilla Methods/check.R rerun/Methods/results Methods/archive
python Prediction/prediction.py "$PRIVATE/context.csv" --out rerun/Prediction/results
python Prediction/check_predictions.py rerun/Prediction/results
cp Figures/reproduce_figures.py rerun/Figures/
python rerun/Figures/reproduce_figures.py
```

The join keys and design indicators remain in the private working files. Do not redistribute context.csv, extras.csv or the annual inputs. Study-specific sample-size checks are intentional. If the release changes, reconcile the coding and counts before interpreting any discrepancies.

The 42,750 annual observations include 8,784 aged 19–39. Cumulative counts following stress, sitting, activity and basic covariate screening are 8,429, 8,060, 8,059 and 8,041. The pooled survey design uses 41,734 records with valid design information before domain restriction. An additional restriction to available information on selected ancillary variables reproduces the old sample alone. The two KDCA survey guides document the stress indicator, duration-based weight pooling, and variation in the sleep items.

## 4. Compare the rerun

Compare the CSV files in `rerun/Methods/results` and `rerun/Prediction/results` against their counterparts in the repository. Start with `domains.csv`, `run_status.csv`, `tests.csv` and the fold summaries. The [manuscript guide](manuscript-guide.md) identifies the rows and columns used for each result. Small numerical differences can arise across platforms or software versions.

The code was reconstructed from the study methods and available verification scripts. The complete earlier bootstrap draw sequence was unavailable. All bootstrap limits were estimated anew with the settings in the [prediction protocol](../Prediction/README.md). Agreement with earlier point scores does not imply identical individual predictions.

## Troubleshooting

- **Several files or no file found for a given year** — the annual directory must contain exactly one CSV with each expected file name, including subdirectories.
- **Unexpected sample count** — check release versions, original codes and missing-value handling. Do not remove respondents outside the age domain before constructing the survey design.
- **Existing output folder** — the R script protects prior results. Start a fresh run in a new directory.
- **Fold totals differ** — verify original record order, the PSU identifiers and the scikit-learn version. Keep the raw files and all intermediate data outside the repository.
