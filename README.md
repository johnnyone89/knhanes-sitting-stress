<div align="center">

# Sedentary time and perceived stress in Korean young adults

**KNHANES 2019–2024 · Repeated cross-sectional study · 8,041 adults aged 19–39**

[![R 4.5.0](https://img.shields.io/badge/R-4.5.0-276DC3?logo=r&logoColor=white)](https://www.r-project.org/)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](requirements.txt)
[![Survey 4.4-2](https://img.shields.io/badge/survey-4.4--2-16745B)](Methods/README.md)
[![XGBoost 3.4.1](https://img.shields.io/badge/XGBoost-3.4.1-AD5715)](Prediction/README.md)

**Under review at *Behavioral Sciences***

[Quick check](#quick-check) · [Tables and figures](docs/manuscript-guide.md) · [Survey code](#survey-analysis) · [Full reproduction](docs/reproduction.md) · [Citation](#citation)

</div>

## What this study asks

How does the probability of reporting high perceived stress vary with daily sitting time? Does that pattern differ between adults who meet the aerobic activity guideline and those who fall below it?

We pooled six annual Korea National Health and Nutrition Examination Surveys (KNHANES). In the primary sample, **2,828 of 8,041** respondents reported high perceived stress. The survey-weighted prevalence was **34.34%**.

| What would you like to check? | Start here |
| --- | --- |
| Recalculate a reported contrast without survey records | [One-command check](#quick-check) |
| Find the exact input rows for a table or panel | [Guide to all nine tables and four figures](docs/manuscript-guide.md) |
| Inspect the survey weights, standardization and variance calculation | [Annotated code links](#survey-analysis) · [Statistical details](Methods/README.md) |
| Compare adjustment sets, spline knots or survey cycles | [Model definitions](Methods/README.md#models) · [Tests](Methods/results/tests.csv) · [Contrasts](Methods/results/contrasts.csv) |
| Inspect prediction, calibration and the bootstrap | [Prediction protocol](Prediction/README.md) · [Paired changes](Prediction/results/paired_differences_8041.csv) |
| Refit every model from authorized survey files | [Environment, inputs and commands](docs/reproduction.md) |

## Quick check

With Python 3.12, the following check runs offline after download. It uses only the standard library and the aggregate CSVs. No survey records, R installation or Python packages are required.

```bash
git clone --branch review-v1 --depth 1 https://github.com/johnnyone89/knhanes-sitting-stress.git
cd knhanes-sitting-stress
python verify.py
```

[Download the review snapshot as a ZIP](https://github.com/johnnyone89/knhanes-sitting-stress/archive/refs/tags/review-v1.zip) if you prefer to skip Git. Extract it, open the folder containing `verify.py` and run the last command.

<details>
<summary><strong>Expected output and limits of this check</strong></summary>

```text
PASS  26 survey specifications. Primary n = 8,041. Weighted prevalence = 34.34%.
PASS  Table 3, 15 vs. 8 hours: 5.655715 - 10.489872 = -4.834157 pp.
PASS  234 contrasts recalculated from standardized probabilities.
PASS  90 restricted-sample curve estimates and confidence limits match the archive.
PASS  n = 7,981. Fold counts, reported PSU overlap and 12 XGBoost scores checked.
PASS  n = 8,041. Fold counts, reported PSU overlap and 12 XGBoost scores checked.
PASS  XGBoost AUROC 0.5858 to 0.5915. Change +0.00578.
Aggregate checks complete. No models were refitted.
```

[verify.py](verify.py) recomputes the probability contrasts, checks reported fold counts and compares the earlier restricted-sample estimates against the archive. It does not estimate models or validate individual records. The [R checks](Methods/check.R) also verify the Holm adjustment, and the [prediction checks](Prediction/check_predictions.py) compare scores and plotting inputs.

</details>

## Reading the results

![Figure 1. Survey-standardized probabilities are similar at 8 and 11 sedentary hours and increase at longer durations in the basic model.](docs/figures/Fig1.png)

**Figure 1.** Estimates for both activity groups use the same weighted covariate distribution. Shading and error bars show pointwise 95% confidence intervals. [Plot values](Methods/results/grid_eligible.csv) · [Data density](Methods/results/support.csv) · [Plotting code](Figures/reproduce_figures.py)

### Worked example from Table 3

The 15-hour comparison subtracts the standardized probability at 8 hours from that at 15 hours. The final row subtracts the two group contrasts **before rounding**.

| Comparison | Difference in percentage points | Pointwise 95% CI |
| --- | ---: | ---: |
| Below the aerobic activity guideline | +10.49 | 5.46 to 15.52 |
| Meets the guideline | +5.66 | 0.44 to 10.87 |
| Meets minus below | **−4.83** | **−12.15 to 2.49** |

The basic model showed evidence of nonlinearity (*p* = 0.0023). The joint interaction was inconclusive (*p* = 0.191). The between-group interval includes zero. These cross-sectional estimates cannot establish a protective effect of physical activity.

[Figure 2](docs/figures/Fig2.png) · [Unrounded contrasts](Methods/results/contrasts.csv) · [Standardized probabilities](Methods/results/probabilities.csv)

### What changed in sensitivity analyses?

- **Adjustment.** In the same 7,985 complete cases, the nonlinearity *p*-value rose from 0.0028 under basic adjustment to 0.1707 after adding work, sleep and health measures. [All model tests](Methods/results/tests.csv)
- **Stress definition.** The primary definition uses the top two responses to BP1. Restricting the outcome to the highest response alone yielded a different exploratory interaction result (*p* = 0.0021). [Outcome coding](prepare.py#L14-L40)
- **Survey period.** The joint comparison of spline terms between 2019–2021 and 2022–2024 gave *p* = 0.383. [Cycle comparison](Methods/results/period_test_eligible.csv)

### Prediction

The fixed XGBoost model had an AUROC of 0.5858 with basic covariates and 0.5915 with both behaviors. The paired increase was 0.00578 (conditional 95% CI 0.00064 to 0.01139). Intervals for changes in average precision and Brier score included zero.

The 1,000 paired bootstrap draws resample primary sampling units within strata while holding out-of-fold predictions fixed. They exclude uncertainty from refitting, retuning and changing the folds. These results apply to the tested configurations and internal validation procedure.

[Figure A1](docs/figures/FigA1.png) · [Calibration and performance](Prediction/results/performance_8041.csv) · [Validation folds](Prediction/results/folds_8041.csv) · [Model fitting](Prediction/prediction.py#L28-L69) · [Bootstrap](Prediction/prediction.py#L75-L92)

## Survey analysis

| Step | What the code does | Source |
| --- | --- | --- |
| Pool six survey years | Check PSU identifiers and annual interview/examination weights. Divide annual weights by the number of years in each analysis. | [Weights](Methods/association.R#L72-L87) · [Survey design](Methods/association.R#L195-L213) |
| Define the domain | Construct the pooled design on 41,734 valid survey records before restricting to eligible respondents. | [Domain restriction](Methods/association.R#L212-L213) |
| Test the curve | Fit survey-weighted logistic models with restricted cubic splines. Separate overall association, nonlinearity and activity interaction. | [Spline basis](Methods/association.R#L146-L162) · [Wald tests](Methods/association.R#L217-L245) |
| Standardize | Average fitted probabilities over one survey-weighted covariate distribution for both activity profiles. | [Common population](Methods/association.R#L301-L316) |
| Estimate uncertainty | Combine coefficient and population contributions. Subtract influence contributions before estimating the variance of each contrast. | [Linearization and covariance](Methods/association.R#L287-L332) |
| Assess robustness | Fit 13 specifications in each of the two analysis samples. | [Model plan](Methods/association.R#L336-L364) · [Sample sizes and knots](Methods/results/domains.csv) |

## Participant selection

The counts below follow Table A2 and the manually prepared PowerPoint flow diagram in Figure A2. [prepare.py](prepare.py#L21-L36) reports the cumulative counts when run on authorized annual files.

| Sequential step | Excluded at step | Remaining |
| --- | ---: | ---: |
| All six annual files | — | 42,750 |
| Age 19–39 years | 33,966 | 8,784 |
| Valid stress response | 355 | 8,429 |
| Valid sedentary time | 369 | 8,060 |
| Valid activity indicator | 1 | 8,059 |
| Complete basic covariates | 18 | 8,041 |
| Valid design information | 0 | **8,041** |

The primary analysis uses **8,041** people. The earlier **7,981**-person restriction excluded 60 additional people and is retained as a sensitivity check. The **7,985** people with complete information on the extended adjustment set form a separate sample for comparing four models with the same participants.

## Reproduce the figures

After [installing the Python dependencies](docs/reproduction.md#1-environment), run the following from the repository root.

```bash
python Figures/reproduce_figures.py --out rendered
```

This produces PNG and vector PDF files for Figures 1, 2 and A1 from the aggregate results. The `_red` variants highlight selected revised labels. Figure A2 is documented in [Participant selection](#participant-selection).

## Data access

The [Korea Disease Control and Prevention Agency](https://knhanes.kdca.go.kr/knhanes/) provides KNHANES microdata under its access conditions. This repository contains source code and aggregate results. Participant records, private intermediate files and individual predictions are excluded. Keep authorized survey files outside the repository.

## Citation

Deok-Jin Jang, Jihoon Moon and Chulhwan Choi. *Sedentary Time, Aerobic Physical Activity Guideline Attainment, and Perceived Stress Among Korean Young Adults: A Repeated Cross-Sectional Study.* Manuscript under review at *Behavioral Sciences*.

For computational reproducibility, cite the [review-v1 snapshot](https://github.com/johnnyone89/knhanes-sitting-stress/tree/review-v1) and the commit identifier used in your analysis.
