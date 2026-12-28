#!/usr/bin/env Rscript
# Association analyses, conditional on harmonized KNHANES records.
# Adapted from the archived prepare_input.py and verify_remaining.R.
# See README.md for inputs. Never use a file limited to the age or analysis domain.
suppressPackageStartupMessages(library(survey))
options(survey.lonely.psu = "fail", na.action = "na.fail", digits = 15)
args <- commandArgs(TRUE)
if (length(args) < 2 || length(args) > 4)
  stop("Usage: Rscript association.R CONTEXT.csv NEW_OUTPUT_FOLDER [ANNUAL_FOLDER|-] [EXTRAS.csv]")
out <- args[2]
if (file.exists(out) || !dir.create(out, recursive = TRUE))
  stop("Select a new, writable output directory. Existing results will not be overwritten.")
save_csv <- function(x, file) write.csv(x, file.path(out, paste0(file, ".csv")), row.names = FALSE)
capture.output(sessionInfo(), file = file.path(out, "software.txt"))
required <- function(x, names_needed) {
  miss <- setdiff(names_needed, names(x))
  if (length(miss)) stop("Missing column(s): ", paste(miss, collapse = ", "))
}
# CSV identifiers are read as strings to avoid losing leading zeroes.
read_fields <- function(path, wanted = NULL) {
  h <- names(read.csv(path, nrows = 0, check.names = FALSE))
  if (anyDuplicated(h)) stop("Duplicate CSV column names")
  take <- if (is.null(wanted)) rep(TRUE, length(h)) else h %in% wanted
  read.csv(path, colClasses = ifelse(take, "character", "NULL"), check.names = FALSE,
           strip.white = TRUE, na.strings = c("", "NA", "NaN", "nan"), fill = FALSE)
}
num <- function(x) {
  z <- suppressWarnings(as.numeric(x))
  if (any(!is.na(x) & !is.finite(z))) stop("Expected a finite number or missing value")
  z
}
binary <- function(x) {
  x[tolower(x) %in% c("true", "t")] <- "1"
  x[tolower(x) %in% c("false", "f")] <- "0"
  z <- num(x)
  stopifnot(all(is.na(z) | z %in% 0:1))
  z
}
key <- function(x) {
  required(x, c("year", "ID"))
  stopifnot(!anyNA(x$ID), !anyNA(x$year))
  k <- paste(x$year, x$ID, sep = "/")
  if (anyDuplicated(k)) stop("Duplicate ID within year")
  k
}
cols <- c("ID", "year", "analysis_included", "valid_survey_design", "age", "sex", "income_4cat",
          "education_4cat", "high_stress", "sedentary_hours", "active", "psu", "kstrata")
d <- read_fields(args[1], c(cols, "wt_pool_6yr", "wt_itvex", "keep", "stress_extreme"))
required(d, cols)
stopifnot(nrow(d) == 42750)
d$year <- num(d$year)
stopifnot(setequal(unique(d$year), 2019:2024))
keys <- key(d)
for (v in c("analysis_included", "valid_survey_design")) {
  d[[v]] <- as.logical(binary(d[[v]]))
  stopifnot(!anyNA(d[[v]]))
}
elig <- d$analysis_included
valid <- d$valid_survey_design
stopifnot(sum(elig) == 8041, all(valid[elig]))
for (v in c("active", "high_stress", "age", "sedentary_hours")) {
  d[[v]][!elig] <- NA
  d[[v]] <- if (v %in% c("active", "high_stress")) binary(d[[v]]) else num(d[[v]])
}
stopifnot(all(complete.cases(d[elig, cols])), all(d$age[elig] %in% 19:39),
          all(d$sedentary_hours[elig] >= 0 & d$sedentary_hours[elig] <= 24))
if ("stress_extreme" %in% names(d)) {
  d$stress_extreme[!elig] <- NA
  d$stress_extreme <- binary(d$stress_extreme)
  stopifnot(all(d$stress_extreme[elig] <= d$high_stress[elig]))
}
if ("wt_pool_6yr" %in% names(d)) d$wt_pool_6yr <- num(d$wt_pool_6yr)
if ("wt_itvex" %in% names(d)) {
  d$wt_itvex <- num(d$wt_itvex)
  expected <- d$wt_itvex / 6
  if ("wt_pool_6yr" %in% names(d))
    stopifnot(isTRUE(all.equal(expected[valid], d$wt_pool_6yr[valid], tolerance = 1e-7)))
  d$wt_pool_6yr <- expected
  weight_source <- "wt_itvex / 6"
} else {
  required(d, "wt_pool_6yr")
  weight_source <- "Supplied wt_pool_6yr. No annual weight to check."
}
stopifnot(all(complete.cases(d[valid, c("wt_pool_6yr", "kstrata", "psu")])),
          all(d$wt_pool_6yr[valid] > 0))
psu_map <- unique(d[valid, c("psu", "kstrata", "year")])
if (anyDuplicated(psu_map$psu)) stop("PSU reused across strata or years. Check coding before pooling.")

# Reconstruct the archived common domain only from documented flags or raw ancillary fields.
if ("keep" %in% names(d)) d$keep <- as.logical(binary(d$keep))
if (length(args) >= 3 && args[3] != "-") {
  get_year <- function(y) {
    files <- list.files(args[3], paste0("^KNHANES_", y, "_ALL.*[.]csv$"),
                        full.names = TRUE, ignore.case = TRUE)
    if (length(files) != 1) stop("Supply exactly one annual CSV for ", y)
    need <- c("ID", "HE_BMI", "EC_wht_23", "EC_occp", "marri_2")
    a <- read_fields(files, c(need, "BP16_21"))
    required(a, need)
    if (!"BP16_21" %in% names(a)) a$BP16_21 <- NA_character_
    a$year <- y
    a[c("year", need, "BP16_21")]
  }
  raw <- do.call(rbind, lapply(2019:2024, get_year))
  ix <- match(keys, key(raw))
  stopifnot(!anyNA(ix))
  raw <- raw[ix, ]
  # Exact archived selection rule, not a new missing-value policy for other analyses.
  flags <- with(raw, data.frame(BMI = is.na(num(HE_BMI)), hours = num(EC_wht_23) %in% 999,
                                job = num(EC_occp) %in% 99, marital = num(marri_2) %in% c(8, 99),
                                bedtime = num(BP16_21) %in% 99))
  exclude <- rowSums(flags) > 0
  if ("keep" %in% names(d)) stopifnot(all(d$keep == (elig & !exclude)))
  d$keep <- elig & !exclude
  why <- apply(flags[elig & exclude, ], 1, function(z) paste(names(flags)[z], collapse = "+"))
  tab <- table(why)
  save_csv(data.frame(reason = names(tab), n = as.vector(tab)), "common_domain_exclusions")
  expected <- c(BMI = 48, hours = 4, job = 3, marital = 3, bedtime = 1, "hours+job" = 1)
  stopifnot(length(tab) == length(expected), all(tab[names(expected)] == expected))
  rm(raw)
}
if ("keep" %in% names(d)) {
  stopifnot(!anyNA(d$keep), all(elig[d$keep]), sum(d$keep) == 7981,
            sum(d$high_stress[d$keep]) == 2807, sum(d$active[d$keep]) == 4598)
}

# Extra covariates must be harmonized separately, including decisions on inapplicable responses.
extra <- character()
if (length(args) == 4) {
  ex <- read_fields(args[4])
  ex$year <- num(ex$year)
  j <- match(keys, key(ex))
  stopifnot(!anyNA(j[elig]))
  extra <- setdiff(names(ex), c("ID", "year"))
  stopifnot(length(extra) > 0, all(grepl("^(factor|numeric)_[A-Za-z0-9_]+$", extra)))
  for (v in extra) d[[v]] <- if (startsWith(v, "factor_")) factor(ex[[v]][j]) else num(ex[[v]][j])
  rm(ex)
}
# Keep the entire valid survey frame, including PSUs that contribute zero domain observations.
d <- d[valid, setdiff(names(d), "ID")]
d$age_c <- d$age - 30
for (v in c("sex", "income_4cat", "education_4cat", "year")) d[[paste0("f_", v)]] <- factor(d[[v]])
d$year_stratum <- interaction(d$year, d$kstrata, drop = TRUE)
minset <- c("age_c", "f_sex", "f_year")
basic <- c(minset, "f_income_4cat", "f_education_4cat")
ref_knots <- c(4, 8, 11, 15)
weighted_q <- function(x, w, p) {
  ii <- order(x)
  cs <- cumsum(w[ii])
  vapply(p, function(a) x[ii][which(cs >= a * sum(w))[1]], numeric(1))
}
rcs <- function(x, k) {
  n <- length(k)
  if (n < 3 || any(diff(k) <= 0)) stop("Knots must be strictly increasing")
  h <- function(z) pmax(x - z, 0)^3
  out <- matrix(x, nrow = length(x), ncol = n - 1)
  for (i in seq_len(n - 2)) {
    a <- (k[n] - k[i]) / (k[n] - k[n - 1])
    out[, i + 1] <- (h(k[i]) - a * h(k[n - 1]) + (a - 1) * h(k[n])) / (k[n] - k[1])^2
  }
  colnames(out) <- paste0("sit", 0:(n - 2))
  out
}
# Unweighted counts, survey-weighted summaries and design-based comparisons by stress.
characteristics <- function(dom, name) {
  tab <- list()
  for (v in c("age", "sedentary_hours", "sex", "income_4cat", "education_4cat", "year", "active")) {
    numeric_var <- v %in% c("age", "sedentary_hours")
    if (numeric_var) {
      p <- svyttest(reformulate("high_stress", response = v), dom)$p.value
    } else {
      temp <- dom
      temp$variables$cat_value <- factor(dom$variables[[v]])
      p <- svychisq(~cat_value + high_stress, temp, statistic = "F")$p.value
    }
    for (group in c("all", "lower", "high")) {
      dg <- switch(group, all = dom, lower = subset(dom, high_stress == 0), high = subset(dom, high_stress == 1))
      if (numeric_var) {
        est <- as.numeric(coef(svymean(reformulate(v), dg)))
        sd <- sqrt(as.numeric(coef(svyvar(reformulate(v), dg))))
        tab[[length(tab) + 1]] <- data.frame(analysis = name, variable = v, category = "", group = group,
           n = nrow(dg$variables), estimate = est, SD = sd, p = as.numeric(p))
      } else {
        for (cat in sort(unique(dom$variables[[v]]))) {
          dg$variables$indicator <- as.numeric(dg$variables[[v]] == cat)
          pct <- 100 * as.numeric(coef(svymean(~indicator, dg)))
          tab[[length(tab) + 1]] <- data.frame(analysis = name, variable = v, category = cat, group = group,
             n = sum(dg$variables$indicator), estimate = pct, SD = NA, p = as.numeric(p))
        }
      }
    }
  }
  do.call(rbind, tab)
}
# Build each design on the full valid frame of the included survey years, then restrict.
run <- function(label, domain, adj = basic, years = 2019:2024, qp = NULL, split = FALSE, extreme = FALSE) {
  frame <- d$year %in% years
  a <- droplevels(d[frame, ])
  a$domain <- domain[frame]
  if (extreme) a$high_stress <- a$stress_extreme
  stopifnot(!anyNA(a$domain), any(a$domain), all(complete.cases(a[a$domain, adj, drop = FALSE])))
  a$w <- a$wt_pool_6yr * (6 / length(years))
  a$stratum <- if (split) a$year_stratum else a$kstrata
  strata_sizes <- table(unique(a[c("stratum", "psu")])$stratum)
  if (any(strata_sizes == 1)) stop("Single-PSU stratum in full design. Review the design specification.")
  base <- a[a$domain, ]
  q4 <- weighted_q(base$sedentary_hours, base$w, c(.05, .35, .65, .95))
  if (label == "common" && !all(q4 == ref_knots)) stop("Common-domain 4-knot audit failed")
  k <- if (is.null(qp)) ref_knots else weighted_q(base$sedentary_hours, base$w, qp)
  s <- rcs(a$sedentary_hours, k)
  term <- colnames(s)
  a[term] <- as.data.frame(s)
  design <- svydesign(ids = ~psu, strata = ~stratum, weights = ~w, data = a, nest = TRUE)
  domain_design <- subset(design, domain)
  if (label %in% c("common", "eligible")) {
    save_csv(characteristics(domain_design, label), paste0("table1_", label))
  }
  fit <- function(interact) {
    f <- reformulate(c(term, "active", adj, if (interact) paste0(term, ":active")), response = "high_stress")
    m <- svyglm(f, domain_design, family = quasibinomial(), influence = interact,
                control = glm.control(epsilon = 1e-12, maxit = 100))
    if (!m$converged || anyNA(coef(m)) || m$df.residual <= 0 || nobs(m) != nrow(base))
      stop("Regression rank, convergence, observations or degrees of freedom invalid")
    m
  }
  main <- fit(FALSE)
  m <- fit(TRUE)
  test <- function(model, what, terms) {
    z <- regTermTest(model, reformulate(terms), method = "Wald")
    data.frame(analysis = label, test = what, F = as.numeric(z$Ftest),
               df_num = z$df, df_den = z$ddf, p = as.numeric(z$p))
  }
  tests <- rbind(test(main, "all_sedentary_terms", term),
                 test(main, "nonlinear_terms", term[-1]),
                 test(m, "interaction_terms", paste0(term, ":active")))
  if (label %in% c("common", "eligible")) {
    # Calendar year indicators absorb the cycle main effect. Compare all spline slopes
    # directly across survey cycles without testing differences between their p-values.
    dperiod <- update(domain_design, late = as.numeric(year >= 2022))
    tx <- paste0(term, ":late")
    period_fit <- svyglm(reformulate(c(term, "active", adj, tx), response = "high_stress"),
                        dperiod, family = quasibinomial(),
                        control = glm.control(epsilon = 1e-12, maxit = 100))
    stopifnot(period_fit$converged, !anyNA(coef(period_fit)), nobs(period_fit) == nrow(base))
    save_csv(test(period_fit, "spline_by_cycle", tx), paste0("period_test_", label))
  }
  w <- base$w
  desc <- data.frame(analysis = label, years = paste(range(years), collapse = "-"),
                     strata = if (split) "year x kstrata" else "kstrata",
                     n = nrow(base), high = sum(base$high_stress), active = sum(base$active),
                     weighted_high_pct = 100 * weighted.mean(base$high_stress, w),
                     design_df = degf(domain_design), residual_df = m$df.residual,
                     knots = paste(k, collapse = " "), domain_p05_p35_p65_p95 = paste(q4, collapse = " "),
                     adjustment = paste(adj, collapse = " + "))
  # Local support within half an hour, half-open intervals. No smoothing or imputation.
  support <- do.call(rbind, lapply(c(4, 8, 11, 13, 15), function(h) {
    do.call(rbind, lapply(0:1, function(g) {
      ix <- base$active == g & base$sedentary_hours >= h - .5 & base$sedentary_hours < h + .5
      data.frame(analysis = label, hours = h, active = g, n = sum(ix),
                 group_weight_pct = 100 * sum(w[ix]) / sum(w[base$active == g]),
                 n_exact_hour = sum(base$active == g & base$sedentary_hours == h))
    }))
  }))
  # Joint categories use <13 h/day and meeting the guideline as the reference.
  dcat <- update(domain_design, hd = as.numeric(sedentary_hours >= 13), below = 1 - active)
  mc <- svyglm(reformulate(c("hd", "below", "hd:below", adj), response = "high_stress"),
               dcat, family = quasibinomial(), control = glm.control(epsilon = 1e-12, maxit = 100))
  stopifnot(mc$converged, !anyNA(coef(mc)), nobs(mc) == nrow(base))
  combine <- function(name, terms) {
    co <- coef(mc)
    a <- as.numeric(names(co) %in% terms)
    stopifnot(sum(a) == length(terms))
    b <- sum(a * co)
    se <- sqrt(drop(t(a) %*% vcov(mc) %*% a))
    cr <- qt(.975, mc$df.residual)
    data.frame(analysis = label, comparison = name, OR = exp(b), low = exp(b - cr * se),
               high = exp(b + cr * se), p = 2 * pt(-abs(b / se), mc$df.residual))
  }
  ors <- rbind(combine("low_below_vs_low_meets", "below"),
               combine("high_meets_vs_low_meets", "hd"),
               combine("high_below_vs_low_meets", c("hd", "below", "hd:below")),
               combine("high_below_vs_high_meets", c("below", "hd:below")),
               combine("ratio_of_ORs", "hd:below"))
  group <- with(base, ifelse(sedentary_hours < 13, "low", "high"))
  status <- with(base, ifelse(active == 1, "meets", "below"))
  groups <- aggregate(cbind(n = rep(1, nrow(base)), cases = base$high_stress),
                      list(analysis = rep(label, nrow(base)), sitting = group, activity = status), sum)
  # Coefficient influences already include survey weights. The second term below
  # represents the empirical covariate distribution. Take differences before estimating SE.
  inf <- attr(m, "influence")
  stopifnot(nrow(inf) == nrow(base), ncol(inf) == length(coef(m)),
            identical(rownames(model.frame(m)), rownames(base)))
  se_of <- function(u) {
    z <- design
    z$variables$lin <- 0
    z$variables$lin[a$domain] <- u / w
    as.numeric(SE(svytotal(~lin, z)))
  }
  tcrit <- qt(.975, m$df.residual)
  probs <- list()
  vals <- list()
  grid <- if (label %in% c("common", "eligible")) seq(4, 15, .25) else c(8, 11, 13, 15)
  for (h in grid) for (g in 0:1) {
    nd <- domain_design$variables
    nd$active <- g
    nd[term] <- as.data.frame(rcs(rep(h, nrow(nd)), k))
    X <- model.matrix(delete.response(terms(m)), nd, contrasts.arg = m$contrasts)[, names(coef(m)), drop = FALSE]
    p <- plogis(drop(X %*% coef(m)))
    mu <- weighted.mean(p, w)
    grad <- colSums(X * (w * p * (1 - p))) / sum(w)
    u <- drop(inf %*% grad) + w / sum(w) * (p - mu)
    se <- se_of(u)
    ci <- plogis(qlogis(mu) + c(-1, 1) * tcrit * se / (mu * (1 - mu)))
    vals[[paste(h, g)]] <- list(mu = mu, u = u)
    probs[[length(probs) + 1]] <- data.frame(analysis = label, hours = h, meets_guideline = g,
                   probability_pct = 100 * mu, CI_low_pct = 100 * ci[1], CI_high_pct = 100 * ci[2])
  }
  diff_of <- function(A, B) list(mu = A$mu - B$mu, u = A$u - B$u)
  rows <- list()
  for (h in c(11, 13, 15)) {
    con <- lapply(0:1, function(g) diff_of(vals[[paste(h, g)]], vals[[paste(8, g)]]))
    con[[3]] <- diff_of(con[[2]], con[[1]])
    for (i in 1:3) {
      mu <- con[[i]]$mu
      se <- se_of(con[[i]]$u)
      rows[[length(rows) + 1]] <- data.frame(analysis = label, ref_hours = 8, hours = h,
            contrast = c("below_guideline", "meets_guideline", "meets_minus_below")[i],
            estimate_pp = 100 * mu, CI_low_pp = 100 * (mu - tcrit * se),
            CI_high_pp = 100 * (mu + tcrit * se), p_pointwise = 2 * pt(-abs(mu / se), m$df.residual))
    }
  }
  contrasts <- do.call(rbind, rows)
  contrasts$p_Holm_9 <- p.adjust(contrasts$p_pointwise, method = "holm")
  list(domains = desc, tests = tests, categorical = ors, joint_counts = groups, support = support, probabilities = do.call(rbind, probs),
       contrasts = contrasts)
}
# Sensitivities are paired on both the eligible and original common domains.
build_plan <- function(core) {
  plan <- list(basic = list(domain = core),
               minimal = list(domain = core, adj = minset),
               knots3 = list(domain = core, qp = c(.10, .50, .90)),
               knots4_reestimated = list(domain = core, qp = c(.05, .35, .65, .95)),
               knots5 = list(domain = core, qp = c(.05, .275, .50, .725, .95)),
               cycle8 = list(domain = core, years = 2019:2021),
               cycle9 = list(domain = core, years = 2022:2024),
               year_strata = list(domain = core, split = TRUE))
  if ("stress_extreme" %in% names(d)) plan$extreme <- list(domain = core, extreme = TRUE)
  if (length(extra)) {
    cc <- core & complete.cases(d[extra])
    plan$basic_extra_complete <- list(domain = cc)
    work <- c("factor_job", "factor_work")
    sleep <- c(work, "numeric_weekdaysleep")
    if (all(work %in% extra)) plan$work <- list(domain = cc, adj = c(basic, work))
    if (all(sleep %in% extra)) plan$work_sleep <- list(domain = cc, adj = c(basic, sleep))
    plan$expanded <- list(domain = cc, adj = c(basic, extra))
  }
  plan
}
plan <- list()
for (s in c("eligible", "common")) {
  if (s == "common" && !"keep" %in% names(d)) next
  variants <- build_plan(if (s == "common") d$keep else d$analysis_included)
  names(variants) <- c(s, paste(s, names(variants)[-1], sep = "_"))
  plan <- c(plan, variants)
}
status <- character()
results <- list()
for (nm in names(plan)) {
  message("Fitting ", nm)
  fit <- tryCatch(do.call(run, c(list(label = nm), plan[[nm]])), error = function(e) e)
  if (inherits(fit, "error")) {
    status[nm] <- paste("FAILED", conditionMessage(fit))
  } else {
    results[[nm]] <- fit
    status[nm] <- "OK"
    if (nm %in% c("eligible", "common")) save_csv(fit$probabilities, paste0("grid_", nm))
  }
}
if (!"common" %in% names(plan)) status["common"] <- "SKIPPED. No common-domain flag or annual files."
if (!length(extra)) status["expanded"] <- "SKIPPED. No harmonized extras file."
save_csv(data.frame(analysis = names(status), status = unname(status)), "run_status")
writeLines(weight_source, file.path(out, "weight_source.txt"))
if (length(results)) for (part in names(results[[1]]))
  save_csv(do.call(rbind, lapply(results, function(r) r[[part]])), part)
if (any(startsWith(status, "FAILED"))) stop("Inspect run_status.csv. Failed estimates have not been substituted.")
message("Review run_status.csv and compare the common-domain estimates with the archive before interpretation.")
