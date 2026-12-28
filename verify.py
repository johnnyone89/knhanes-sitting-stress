"""Verify aggregate KNHANES results offline, using only the Python standard library."""
import csv
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSOC = ROOT / "Methods" / "results"
PRED = ROOT / "Prediction" / "results"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one(rows, **filters):
    matches = [r for r in rows if all(r[key] == value for key, value in filters.items())]
    require(len(matches) == 1, f"Expected one row matching {filters}, got {len(matches)}")
    return matches[0]


def close(actual, expected, label, tolerance=1e-8):
    require(isclose(float(actual), float(expected), abs_tol=tolerance, rel_tol=0),
            f"{label}: {actual} differs from {expected}")


def associations():
    runs = read(ASSOC / "run_status.csv")
    domains = read(ASSOC / "domains.csv")
    labels = {r["analysis"] for r in runs}
    require(len(runs) == len(labels) == 26 and all(r["status"] == "OK" for r in runs),
            "Expected 26 successful survey specifications.")
    require(len(domains) == 26 and {r["analysis"] for r in domains} == labels,
            "Survey domain labels differ from run status.")
    for label, n in [("eligible", 8041), ("common", 7981), ("eligible_expanded", 7985),
                     ("eligible_basic_extra_complete", 7985)]:
        close(one(domains, analysis=label)["n"], n, label)
    primary = one(domains, analysis="eligible")
    close(primary["high"], 2828, "BP1 events")
    close(primary["weighted_high_pct"], 34.33584877, "weighted prevalence")
    print("PASS  26 survey specifications. Primary n = 8,041. Weighted prevalence = 34.34%.")

    anchors = read(ASSOC / "probabilities.csv")
    contrasts = read(ASSOC / "contrasts.csv")
    require(len(contrasts) == 26 * 9, "Expected nine contrasts per model.")
    for name in sorted(labels):
        table = [r for r in anchors if r["analysis"] == name]
        def prob(hour, group):
            return float(one(table, hours=str(hour), meets_guideline=str(group))["probability_pct"])
        for h in (11, 13, 15):
            b, m = (prob(h, g) - prob(8, g) for g in (0, 1))
            for label, value in [("below_guideline", b), ("meets_guideline", m),
                                 ("meets_minus_below", m - b)]:
                row = one(contrasts, analysis=name, hours=str(h), contrast=label)
                close(row["estimate_pp"], value, f"{name} / {label} / {h}h")
            if name == "eligible" and h == 15:
                close(m - b, -4.8341574914, "Table 3 primary contrast")
                print(f"PASS  Table 3, 15 vs. 8 hours: {m:.6f} - {b:.6f} = {m-b:.6f} pp.")
    print("PASS  234 contrasts recalculated from standardized probabilities.")

    observed = read(ASSOC / "grid_common.csv")
    archived = read(ROOT / "Methods/archive/Figure1_curve_values.csv")
    require(len(observed) == len(archived) == 90, "Incorrect archived curve length.")
    for ref in archived:
        fitted = one(observed, hours=f"{float(ref['hours']):g}",
                     meets_guideline=ref["meets_guideline"])
        for key in ("probability_pct", "CI_low_pct", "CI_high_pct"):
            close(fitted[key], ref[key], key)
    print("PASS  90 restricted-sample curve estimates and confidence limits match the archive.")


def prediction():
    for n, cases in ((7981, 2807), (8041, 2828)):
        folds = read(PRED / f"folds_{n}.csv")
        require(len(folds) == len({r["fold"] for r in folds}) == 5, "Expected five folds.")
        require(all(int(r["psu_overlap"]) == 0 for r in folds), "A fold reports PSU overlap.")
        require(sum(int(r["n_validation"]) for r in folds) == n, "Invalid fold totals.")
        require(sum(int(r["events_validation"]) for r in folds) == cases, "Invalid event totals.")
        data = read(PRED / f"performance_{n}.csv")
        ref_path = "archive" if n == 7981 else "results"
        reference = read(ROOT / "Prediction" / ref_path / "XGB_Weighted_Performance.csv")
        require(len(reference) == 4, "Expected four XGBoost configurations.")
        for ref in reference:
            for metric, key in [("AUROC", "AUROC"), ("AP", "average_precision"), ("Brier", "Brier")]:
                fit = one(data, algorithm="XGB", inputs=ref["model"], metric=metric)
                close(fit["estimate"], ref[key], f"{n} / {metric}")
        print(f"PASS  n = {n:,}. Fold counts, reported PSU overlap and 12 XGBoost scores checked.")
        if n == 8041:
            delta = one(read(PRED / "paired_differences_8041.csv"), algorithm="XGB", inputs="both",
                        reference_algorithm="XGB", reference_inputs="baseline", metric="AUROC")
            scores = [float(one(data, algorithm="XGB", inputs=k, metric="AUROC")["estimate"])
                      for k in ("baseline", "both")]
            close(scores[1] - scores[0], delta["estimate"], "Table 5 and Table A4")
            print(f"PASS  XGBoost AUROC {scores[0]:.4f} to {scores[1]:.4f}. Change {scores[1]-scores[0]:+.5f}.")


if __name__ == "__main__":
    associations()
    prediction()
    print("Aggregate checks complete. No models were refitted.")
