#!/usr/bin/env Rscript
# Run from the Methods folder: Rscript check.R results archive
args <- commandArgs(TRUE)
if (length(args) != 2) stop("Pass the result directory and archive directory.")
read_out <- function(name) read.csv(file.path(args[1], paste0(name, ".csv")))
status <- read_out("run_status")
stopifnot(all(status$status == "OK"), nrow(status) == 26)
dom <- read_out("domains")
stopifnot(nrow(dom) == 26, setequal(dom$analysis, status$analysis))
check <- function(nm, n, cases) {
  r <- dom[dom$analysis == nm, ]
  stopifnot(nrow(r) == 1, r$n == n, r$high == cases)
}
check("eligible", 8041, 2828)
check("common", 7981, 2807)
check("eligible_extreme", 8041, 553)
stopifnot(all(dom$n[dom$analysis %in% c("eligible_expanded", "eligible_basic_extra_complete",
                                       "eligible_work", "eligible_work_sleep")] == 7985))
p <- read_out("probabilities")
co <- read_out("contrasts")
tests <- read_out("tests")
stopifnot(nrow(co) == 26 * 9, nrow(tests) == 26 * 3, !anyNA(tests), !anyNA(co), !anyNA(p))
for (nm in status$analysis) {
  a <- subset(p, analysis == nm)
  b <- subset(co, analysis == nm)
  stopifnot(all(a$probability_pct >= a$CI_low_pct & a$probability_pct <= a$CI_high_pct),
            all(b$estimate_pp >= b$CI_low_pp & b$estimate_pp <= b$CI_high_pp),
            max(abs(p.adjust(b$p_pointwise, "holm") - b$p_Holm_9)) < 1e-10)
  g <- function(h) {
    i <- a[a$hours == h, ]
    stopifnot(nrow(i) == 2)
    i$probability_pct[order(i$meets_guideline)]
  }
  for (h in c(11, 13, 15)) {
    delta <- g(h) - g(8)
    ref <- c(below_guideline = delta[1], meets_guideline = delta[2], meets_minus_below = diff(delta))
    z <- b[b$hours == h, ]
    stopifnot(max(abs(z$estimate_pp - ref[z$contrast])) < 1e-10)
  }
}
compare <- function(data, reference, keys, count) {
  ref <- read.csv(file.path(args[2], reference))
  fields <- setdiff(names(ref), keys)
  x <- merge(subset(data, analysis == "common"), ref, by = keys, suffixes = c(".new", ".reference"))
  stopifnot(nrow(x) == count, nrow(ref) == count, !anyDuplicated(x[keys]))
  err <- max(abs(as.matrix(x[paste0(fields, ".new")]) - as.matrix(x[paste0(fields, ".reference")])))
  stopifnot(err < 1e-8)
  cat(sprintf("%s: %d rows. Largest absolute difference %.4g.\n", reference, count, err))
}
compare(p, "Probability_Anchors_R.csv", c("hours", "meets_guideline"), 8)
compare(p, "Figure1_curve_values.csv", c("hours", "meets_guideline"), 90)
compare(co, "All_Contrasts_R.csv", c("ref_hours", "hours", "contrast"), 9)
cat("PASS. All reported domains, contrasts and archive checks completed.\n")
