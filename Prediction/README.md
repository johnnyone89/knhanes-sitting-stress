# Internal prediction benchmark

These analyses used the supplied 2019–2024 KNHANES survey data. The files in this folder contain aggregate results and code. Keep the authorized participant-level input in a separate, private location.

## Execution

Use Python 3.12.14 on 64-bit Linux with CPU XGBoost. From this folder, run

```sh
python -m pip install -r requirements.txt
python prediction.py /path/to/context.csv --out /path/to/new_results
```

Use the pooled context CSV from the study data-preparation script, in the original within-year record order with years ascending. Its required columns are listed in the script. In particular, `analysis_included` selects 8,041 basic-model-eligible participants, and `keep` selects 7,981 participants in the originally reported subset. The binary outcome is `high_stress`. The PSU identifier is read as a string. Keep the original pooled design variables and do not duplicate participants across years.

## Procedures

The primary analysis uses 8,041 participants. A separate run on the 7,981-person subset checks agreement with archived results. Each sample independently uses five shuffled StratifiedGroupKFold splits by stress status and original PSU (seed 20261023). Every participant contributes to one validation fold. All models for a given sample share the splits. Each fold uses the training mean of the pooled survey weight to normalize its training weights to mean one.

Four sets use identical predictor definitions across the two learners. The basic set contains age and fold-encoded categorical sex, income quartile, education and survey year. The three augmented sets add daily sedentary hours, binary aerobic guideline attainment, or both. The “only” suffix refers to the added behavior. All sets include the basic covariates.

* The fixed XGBoost classifier uses logistic loss, 200 trees, depth 2, learning rate 0.03, minimum child weight 10, L2 penalty 5, histogram construction, one CPU thread and seed 20261023. Other options use version 3.4.1 defaults. Full one-hot encoding is learned in the training fold. No tuning, class reweighting or threshold selection is performed.
* The conventional logistic benchmark is unpenalized. It fits an intercept and main effects with linear age and, when included, linear sedentary hours. One indicator per categorical variable serves as the reference. Numeric predictors are centered using the training mean. No interaction or spline terms are used in this predictive benchmark.

The survey-weighted scores pool held-out probabilities across folds. AUROC accounts for ties. Average precision (AP) is a step integral weighted by recall increments. The Brier score is mean squared probability error. Calibration-in-the-large is the intercept in a weighted logistic model of the outcome using the predicted log odds as a fixed offset. The calibration slope comes from a separate weighted logistic model with a freely estimated intercept and the predicted log odds as the sole predictor. Ideal values are 0 and 1, respectively.

In each sample, 1,079 PSUs were represented across 54 strata, all with at least two represented PSUs. A fresh NumPy default random generator starts at seed 20261023 for each sample. Within every stratum with m represented PSUs, m PSUs are drawn with replacement. Each PSU multiplicity multiplies the original evaluation weight of every participant in that PSU. The 1,000 bootstrap draws are paired across algorithms and predictor sets. Scores, calibration coefficients and paired score differences are recomputed using the same fitted out-of-fold probabilities. The limits are the 2.5th and 97.5th percentiles with linear interpolation. These exploratory intervals exclude uncertainty from refitting the prediction models, retuning and changing the fold assignments. There is no multiplicity adjustment or external validation. Differences across samples also reflect changes to the folds and models.

## Files and validation

* `performance_N.csv` gives estimates and conditional 95% intervals for discrimination, AP, Brier score and calibration.
* `paired_differences_N.csv` gives paired changes in the three performance scores. Every change is the first model minus the reference model. Higher AUROC and AP, and lower Brier scores, favor the first model.
* `folds_N.csv` gives aggregate validation counts and verifies zero PSU overlap for each fold.
* `XGB_Weighted_Performance.csv` and `XGB_Fixed_OOF_Intervals.csv` contain the same 8,041-person XGBoost results in the figure input format.

The script checks complete out-of-fold coverage, disjoint training and validation PSUs, and numerical convergence. Independent scikit-learn metric functions and SciPy calibration equation solvers cross-check the full-sample estimates and the first bootstrap replicate for each fitted predictor set. Across all 12 archived XGBoost point scores for 7,981 participants, the largest absolute discrepancy was 1.12 × 10⁻¹⁵ or less. The original bootstrap draw sequence was unavailable, so the 7,981-person confidence limits here are newly calculated. Agreement in aggregate point scores cannot establish identity of the original participant-level predictions.
