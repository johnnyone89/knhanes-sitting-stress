# Reproducing the manuscript tables and figures

The 2019–2024 Korea National Health and Nutrition Examination Survey included **8,041 eligible adults aged 19–39**. Of these, 2,828 reported high perceived stress, a survey-weighted prevalence of **34.34%**.

- Sedentary time showed a nonlinear association with high perceived stress (*p* = 0.0023). Evidence for an interaction with aerobic activity guideline attainment was inconclusive (*p* = 0.191).
- Comparing 15 with 8 sedentary hours per day, standardized probabilities differed by 10.49 percentage points below the guideline and 5.66 points among those meeting it. The difference between contrasts was **−4.83 points** (95% CI −12.15 to 2.49).
- The association was sensitive to adjustment. Among the same 7,985 complete cases, the nonlinearity test changed from *p* = 0.0028 with basic adjustment to *p* = 0.1707 after including work, sleep and health measures.
- In the tested XGBoost models, adding both behaviors increased the area under the receiver operating characteristic curve (AUROC) from 0.5858 to 0.5915. The paired change was +0.00578 (conditional 95% CI 0.00064 to 0.01139).

Use the linked aggregate files to check the values in the manuscript under review without participant records. The [repository instructions](../README.md) cover environment setup and rerunning the analyses with authorized survey data. Round only the final values.

## Tables 1–4 · Survey-weighted associations

Use `analysis = eligible` unless a different sample is specified. The [sample summary](../Methods/results/domains.csv) gives `n`, `high`, `weighted_high_pct`, `knots` and `adjustment`. The original restricted sample (`common`, 7,981 participants) is separate from the 7,985 complete cases used to compare adjustment sets.

| Table | Output and selection |
| --- | --- |
| 1. Participant characteristics | Group [table1_eligible.csv](../Methods/results/table1_eligible.csv) by `variable` and `category`. Display `group` as `all`, `lower`, `high`. Use weighted `estimate` ± `SD` for continuous measures and unweighted `n` with weighted within-column `estimate` (%) for categories. Show `p` once per variable. |
| 2. Joint profiles | Read `n` and `cases` by `sitting` and `activity` from [joint_counts.csv](../Methods/results/joint_counts.csv). In [categorical.csv](../Methods/results/categorical.csv), use `OR`, `low`, `high` and `p`. The reference is under 13 hours and meeting the guideline. The last row uses `comparison = high_below_vs_high_meets`. The text reports `ratio_of_ORs` separately. |
| 3. Probability contrasts | In [contrasts.csv](../Methods/results/contrasts.csv), use `ref_hours = 8` and `hours` 11, 13 and 15. Display `estimate_pp`, `CI_low_pp` and `CI_high_pp` for each `contrast`. Take `p_pointwise` from `meets_minus_below`. The text also reports `p_Holm_9` across nine exploratory tests. Intervals are pointwise. |
| 4. Sensitivity analyses | Join the sample summary to [tests.csv](../Methods/results/tests.csv) by `analysis`. Use `p` for `all_sedentary_terms`, `nonlinear_terms` and `interaction_terms`. For the last column, select `hours = 15` and `contrast = meets_minus_below` in [contrasts.csv](../Methods/results/contrasts.csv). |

**Table 4 row order** follows these `analysis` values.

1. Primary and restricted samples — `eligible`, `common`
2. Covariates, knots and strata — `eligible_minimal`, `eligible_knots3`, `eligible_knots5`, `eligible_year_strata`
3. Survey cycles — `eligible_cycle8`, `eligible_cycle9`. The [direct comparison](../Methods/results/period_test_eligible.csv) uses `spline_by_cycle`.
4. Matched complete cases — `eligible_basic_extra_complete`, `eligible_work`, `eligible_work_sleep`, `eligible_expanded`
5. Highest stress category only — `eligible_extreme`

## Table 5 and Appendix Tables A1–A4

The prediction files use `algorithm` values `XGB` and `Logistic`. All four `inputs` sets include basic covariates. In order, they are `baseline`, `sitting_only`, `activity_only` and `both`. Read `estimate`, `lower_95` and `upper_95` for each metric.

| Table | Output and selection |
| --- | --- |
| 5. Prediction performance | Use `AUROC`, `AP` (average precision) and `Brier` from [performance_8041.csv](../Prediction/results/performance_8041.csv). For the change in AUROC, filter [paired_differences_8041.csv](../Prediction/results/paired_differences_8041.csv) to `metric = AUROC`, `reference_inputs = baseline` and `algorithm = reference_algorithm`. |
| A1. Absolute performance and calibration | Use all five metrics from [performance_8041.csv](../Prediction/results/performance_8041.csv), including `Calibration_in_large` and `Calibration_slope`. |
| A2. Participant selection | Trace [eligibility and cumulative counts](../prepare.py#L14-L36). Subtract successive counts to obtain exclusions. The [optional audit](../Methods/association.R#L89-L123) checks the six reasons for the 60 additional exclusions. |
| A3. Prediction specifications | Check [model fitting](../Prediction/prediction.py#L20-L68), [resampling](../Prediction/prediction.py#L75-L92) and [fold counts](../Prediction/results/folds_8041.csv). Across five folds, `n_validation` sums to 8,041 and each `psu_overlap` is zero. |
| A4. Paired changes | In [paired_differences_8041.csv](../Prediction/results/paired_differences_8041.csv), keep matching algorithms. Select the three XGBoost additions against `baseline`, then `both` against `sitting_only`. For logistic regression, select `both` against `baseline`. Show all three metrics. |

Differences are the first model minus its reference. The 1,000 paired bootstrap draws resampled primary sampling units within strata. Confidence intervals condition on fixed out-of-fold predictions and exclude uncertainty from refitting, retuning or changing the folds.

## Figures

Run this command from the repository root to generate PDF and PNG files from the aggregate results.

```sh
python Figures/reproduce_figures.py --out rendered
```

| Figure | Data behind each panel |
| --- | --- |
| 1. Standardized probabilities | A uses [grid_eligible.csv](../Methods/results/grid_eligible.csv) at quarter-hour intervals by `meets_guideline` (0 below, 1 meets). Plot `probability_pct`, `CI_low_pct` and `CI_high_pct`. B selects 8, 11, 13 and 15 hours. For the caption, sum `n_exact_hour` over activity groups at 4 and 15 hours in [support.csv](../Methods/results/support.csv). |
| 2. Probability differences | Use the [Table 3 rows](../Methods/results/contrasts.csv). A shows `below_guideline` and `meets_guideline`. B shows `meets_minus_below`. |
| A1. XGBoost discrimination | A uses `AUROC` by `model` from [XGB_Weighted_Performance.csv](../Prediction/results/XGB_Weighted_Performance.csv). B uses `delta`, `CI_low` and `CI_high` from [XGB_Fixed_OOF_Intervals.csv](../Prediction/results/XGB_Fixed_OOF_Intervals.csv) where `reference = baseline` and `metric = AUROC`. |
| A2. Participant flow | The authors prepared this diagram in PowerPoint. Verify the unweighted counts against the [selection sequence](../README.md#participant-selection) and [preprocessing code](../prepare.py#L21-L36). |
