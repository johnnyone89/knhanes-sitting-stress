# Survey-weighted association analyses

## Run and verify

The R scripts reproduce the revised associations from harmonized 2019–2024 KNHANES records. This directory contains source code, aggregate estimates and archived aggregate checks. Obtain the annual health interview and examination microdata from the Korea Disease Control and Prevention Agency under its access conditions. Keep participant files in a private directory.

Run the companion `prepare.py` on the six annual CSVs, `KNHANES_2019_ALL.csv` through `KNHANES_2024_ALL.csv`. Pass the directory containing the annual files and a private output directory as its two arguments. It produces `context.csv` and `extras.csv`. From the directory containing this README, run the following commands. Substitute the path to your private directory. Choose a new directory name for each run.

```sh
Rscript --vanilla association.R /path/to/private/context.csv rerun - /path/to/private/extras.csv
Rscript --vanilla check.R rerun archive
```

The analysis used R 4.5.0 and survey 4.4-2. Install the survey package and its dependencies before running. Session details are in `results/software.txt`. The hyphen tells the script to use the common-sample flag provided by the preprocessing step. An alternative is to replace it with a single directory containing all six annual CSVs. In that mode, the script independently reconstructs and checks the 60 additional exclusions against the archived rule. That optional audit is unnecessary for the standard invocation above.

To check the distributed estimates without participant data, use `Rscript --vanilla check.R results archive`. The checks require all 26 runs to succeed. They check each contrast against its underlying probabilities and verify the nine-test Holm adjustment within each run. They also compare the 7,981-person analysis against the archived eight probability anchors, the complete 90-row figure grid and nine contrasts, including interval limits. The tolerance is 1e−8 in the output units. See `validation.txt` for the observed differences. These are numerical checks against earlier estimates on the same records.

## Survey frame and outcomes

The context file includes all 42,750 survey records, keyed by ID and year. It contains design eligibility, core eligibility (`analysis_included`), the archived domain (`keep`), and the survey and analysis fields referenced in the script. The code checks that each PSU maps to one year and stratum. It constructs the survey design with all valid design records from the included years, using the original PSU and stratum identifiers, nesting enabled and annual interview/examination weights divided by the number of pooled years. Age and analysis eligibility are then applied by domain subsetting. For the alternative stratification, it crosses year with the original stratum.

The revised domain (`eligible`) includes 8,041 participants aged 19–39 with complete basic variables. The original domain (`common`) has 7,981. High perceived stress is BP1 responses 1 or 2 versus 3 or 4. In the exploratory `extreme` analyses the outcome is response 1 versus 2–4. Counts and tests in those rows refer to this different outcome.

## Models

Each domain runs through the following 13 specifications. The alternative specifications assess sensitivity and should be interpreted together. Some are intentionally identical when the underlying data or knots agree.

| Analysis suffix | Specification |
|---|---|
| No suffix | Basic model with age, sex, household income quartile, education, survey year and activity status |
| minimal | Age, sex, survey year and activity status |
| knots3 | Knots at the weighted 10th, 50th and 90th percentiles |
| knots4_reestimated | Weighted 5th, 35th, 65th and 95th percentiles |
| knots5 | Weighted 5th, 27.5th, 50th, 72.5th and 95th percentiles |
| cycle8, cycle9 | Basic model in 2019–2021 and 2022–2024 separately |
| year_strata | Basic model with year-specific strata |
| extreme | Basic model with the single highest BP1 category as the outcome |
| basic_extra_complete | Basic model on complete cases for all seven extra variables |
| work | Same complete cases with occupation and weekly work-hour category added |
| work_sleep | Work model plus weekday sleep duration |
| expanded | Work and sleep model plus BMI, self-rated health, current smoking and monthly alcohol consumption |

Unless specified otherwise, restricted cubic spline knots are fixed at 4, 8, 11 and 15 hours per day. Weighted percentiles use the first observed value reaching the target cumulative weight. No knot reselection uncertainty is included. Occupation and work-hour coding preserves inapplicable responses as separate categories. Weekday sleep uses reported duration in 2019, 2020, 2022 and 2023 and the overnight interval from bedtime to waking in 2021 and 2024. This measure varies in ascertainment across years. The four matched adjustment models use the same 7,985 complete records in the revised domain. Variables added to these models may precede or follow the behaviors of interest. Differences between models cannot identify a causal pathway.

## Tests, standardization and uncertainty

The additive survey logistic model provides joint Wald F tests for all sedentary-time terms and for their nonlinear subset. A second model tests all spline-by-activity products jointly. The direct survey-cycle comparison adds the three spline-by-cycle products to the basic model, with survey-year indicators absorbing the cycle main effect. The categorical 13-hour model is exploratory.

For each hour and activity combination the interaction model predicts a probability for every participant in that analysis domain. These probabilities are averaged with survey weights across the entire domain, so both activity groups share one covariate distribution. Each comparison uses its own analysis domain. If p_i is a fitted probability, X_i its design row, W the sum of weights and μ the weighted mean probability, the derivative is

    g = sum_i w_i p_i (1 - p_i) X_i / W.

The observation-level linearized contribution is the fitted coefficient influence projected onto g plus w_i (p_i − μ) / W. The coefficient influence from survey already includes its weight. Within-group and between-group differences are formed by subtracting these contributions before variance estimation, preserving covariance. The code assigns zero contributions outside the domain and uses a design-based total of contributions divided by person weights. Intervals use model residual degrees of freedom. Probability intervals are back-transformed from the logit scale. Differences are on the percentage-point scale.

## Finding the estimates

- `run_status.csv` and `domains.csv` identify complete runs, domain sizes, outcome counts, weighting, knots and covariates.
- `table1_*.csv` provides means, design-based SDs and unweighted counts with survey-weighted within-column percentages. The p-value is repeated for all entries of each characteristic.
- `tests.csv` and `period_test_*.csv` provide Wald statistics, degrees of freedom and p-values.
- `joint_counts.csv` and `categorical.csv` give unweighted counts and adjusted odds ratios for the 13-hour split. The final row for each specification is the multiplicative interaction expressed as a ratio of odds ratios.
- `grid_*.csv` contains both activity curves from 4 to 15 hours in quarter-hour steps. `support.csv` reports unweighted counts and within-activity weighted percentages for [h − 0.5, h + 0.5), plus the unweighted exact-hour count.
- `probabilities.csv` and `contrasts.csv` give pointwise 95% intervals. `p_Holm_9` adjusts the nine exploratory contrast p-values within each specification only. Neither intervals nor the full set of sensitivity analyses are multiplicity-adjusted. Use the full-precision values for subtraction and round only for display.
