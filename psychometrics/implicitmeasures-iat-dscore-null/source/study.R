# implicitMeasures IAT D-score study. ALL trial data are SYNTHETIC (no human participants); every random draw is seeded.
suppressMessages({library(implicitMeasures); library(jsonlite)})
OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
SEED <- 20202394; N <- 120; NTRIAL <- 40; DMU <- 150; DMU_SD <- 120; CORR_MS <- 300; P_FAST <- 0.02
PERR <- c(0.02, 0.08, 0.16, 0.25); POUT <- c(0, 0.05); ALGS <- paste0("d", 1:6)
BLOCKS <- c("practice_MappingA", "test_MappingA", "practice_MappingB", "test_MappingB")
locate <- function(name) {
  p <- file.path(OUT, name); if (file.exists(p)) return(p)
  hits <- list.files("inputs", pattern = paste0("^", gsub("\\.", "\\\\.", name), "$"), recursive = TRUE, full.names = TRUE)
  if (length(hits)) return(hits[1]); stop("Missing input ", name)
}
w <- function(df, name) write.csv(df, file.path(OUT, name), row.names = FALSE)
wj <- function(x, name) write(toJSON(x, auto_unbox = TRUE, pretty = TRUE, digits = NA), file.path(OUT, name))
simulate <- function(cohort, dmu, dmu_sd, perr, pout, seed) {
  set.seed(seed); rows <- vector("list", N)
  for (i in seq_len(N)) {
    base <- rnorm(1, 700, 90); shift <- rnorm(1, dmu, dmu_sd)
    rows[[i]] <- do.call(rbind, lapply(BLOCKS, function(b) {
      lat <- base + rnorm(NTRIAL, 0, 80) + rexp(NTRIAL, 1 / 200) + if (grepl("MappingB", b)) shift else 0
      correct <- as.integer(runif(NTRIAL) >= perr); lat <- lat + (1 - correct) * CORR_MS
      fast <- runif(NTRIAL) < P_FAST; lat[fast] <- runif(sum(fast), 150, 380)
      slow <- runif(NTRIAL) < pout; lat[slow] <- lat[slow] + runif(sum(slow), 1000, 3000)
      data.frame(cohort = cohort, participant = sprintf("p%03d", i), blockcode = b, trial = seq_len(NTRIAL),
                 latency = round(pmax(lat, 150)), correct = correct, true_shift_ms = shift)
    }))
  }
  do.call(rbind, rows)
}
score <- function(df) {
  cl <- clean_iat(df, sbj_id = "participant", block_id = "blockcode", latency_id = "latency", accuracy_id = "correct",
                  mapA_practice = "practice_MappingA", mapA_test = "test_MappingA",
                  mapB_practice = "practice_MappingB", mapB_test = "test_MappingB")
  d <- cl[[1]]; res <- NULL; rel <- c()
  for (a in ALGS) {
    s <- compute_iat(d, Dscore = a); rel[a] <- IAT_rel(s)[[1]]
    x <- data.frame(participant = s$participant, algorithm = a, dscore = s[[paste0("dscore_", a)]])
    res <- rbind(res, x)
  }
  list(scores = res, rel = rel)
}
read_cohort <- function(name) read.csv(locate(name), stringsAsFactors = FALSE)

generate <- function() {
  b <- simulate("baseline", DMU, DMU_SD, 0.08, 0, SEED); w(b, "cohort_baseline.csv")
  n <- simulate("null", 0, 0, 0.08, 0, SEED + 1); w(n, "cohort_null.csv")
  k <- 0; sw <- NULL
  for (pe in PERR) for (po in POUT) { k <- k + 1; sw <- rbind(sw, transform(simulate(sprintf("perr%.2f_pout%.2f", pe, po), DMU, DMU_SD, pe, po, SEED + 100 + k), p_err = pe, p_out = po)) }
  w(sw, "cohort_sweep.csv")
  wj(list(seed = SEED, participants = N, trials_per_block = NTRIAL, blocks = BLOCKS, baseline_shift_ms = DMU, shift_sd_ms = DMU_SD,
          error_correction_ms = CORR_MS, fast_anticipation_rate = P_FAST, p_err_grid = PERR, p_out_grid = POUT, baseline_p_err = 0.08,
          implicitMeasures_version = as.character(packageVersion("implicitMeasures")), r_version = R.version.string,
          note = "SYNTHETIC ex-Gaussian IAT latencies; MappingB = incompatible mapping; no human-subjects data"), "config.json")
}
baseline <- function() {
  s <- score(read_cohort("cohort_baseline.csv")); w(s$scores, "baseline_dscores.csv")
  wide <- reshape(s$scores, idvar = "participant", timevar = "algorithm", direction = "wide"); m <- as.matrix(wide[, -1]); colnames(m) <- ALGS
  cm <- cor(m); w(data.frame(algorithm = ALGS, cm, check.names = FALSE), "baseline_correlations.csv")
  w(data.frame(algorithm = ALGS, mean_d = colMeans(m), sd_d = apply(m, 2, sd), reliability_practice_test = as.numeric(s$rel[ALGS]),
               spearman_brown = 2 * as.numeric(s$rel[ALGS]) / (1 + as.numeric(s$rel[ALGS]))), "baseline_summary.csv")
}
sweep <- function() {
  sw <- read_cohort("cohort_sweep.csv"); out <- NULL
  for (co in unique(sw$cohort)) {
    sub <- sw[sw$cohort == co, ]; s <- score(sub)$scores
    a <- aggregate(dscore ~ algorithm, s, function(x) c(mean = mean(x), sd = sd(x)))
    out <- rbind(out, data.frame(p_err = sub$p_err[1], p_out = sub$p_out[1], algorithm = a$algorithm, mean_d = a$dscore[, "mean"], sd_d = a$dscore[, "sd"]))
  }
  w(out, "error_outlier_sweep.csv")
}
nullctl <- function() {
  s <- score(read_cohort("cohort_null.csv"))$scores; w(s, "null_dscores.csv")
  out <- do.call(rbind, lapply(ALGS, function(a) { x <- s$dscore[s$algorithm == a]; t <- t.test(x)
    data.frame(algorithm = a, mean_d = mean(x), se = sd(x) / sqrt(length(x)), ci_low = t$conf.int[1], ci_high = t$conf.int[2], t = unname(t$statistic), p_value = t$p.value) }))
  w(out, "null_control.csv")
}
aggregate_all <- function() {
  cfg <- fromJSON(locate("config.json")); B <- read.csv(locate("baseline_summary.csv")); C <- read.csv(locate("baseline_correlations.csv"), check.names = FALSE)
  S <- read.csv(locate("error_outlier_sweep.csv")); Nl <- read.csv(locate("null_control.csv"))
  r34 <- C[C$algorithm == "d3", "d4"]; r56 <- C[C$algorithm == "d5", "d6"]
  hi <- S[S$p_err == 0.25 & S$p_out == 0, ]; lo <- S[S$p_err == 0.02 & S$p_out == 0, ]
  g <- function(d, a) d$mean_d[d$algorithm == a]
  div_hi <- max(abs(g(hi, "d4") - g(hi, "d3")), abs(g(hi, "d6") - g(hi, "d5"))); div_lo <- max(abs(g(lo, "d4") - g(lo, "d3")), abs(g(lo, "d6") - g(lo, "d5")))
  crit <- list(
    C1a_baseline_mean_d_range = list(observed = range(B$mean_d), tolerance = c(0.35, 0.85), pass = all(B$mean_d >= 0.35 & B$mean_d <= 0.85)),
    C1b_r_d3_d4 = list(observed = r34, tolerance = 0.95, pass = r34 >= 0.95),
    C1c_r_d5_d6 = list(observed = r56, tolerance = 0.95, pass = r56 >= 0.95),
    C1d_min_practice_test_reliability = list(observed = min(B$reliability_practice_test), tolerance = 0.70, pass = min(B$reliability_practice_test) >= 0.70),
    C2a_penalty_divergence_perr025 = list(observed = div_hi, observed_at_perr002 = div_lo, tolerance = 0.03, pass = div_hi >= 0.03),
    C2b_all_sweep_means_positive = list(observed = min(S$mean_d), tolerance = 0, pass = all(S$mean_d > 0)),
    C3a_null_abs_mean_le_3se = list(observed = max(abs(Nl$mean_d) / Nl$se), tolerance = 3, pass = all(abs(Nl$mean_d) <= 3 * Nl$se)),
    C3b_null_abs_mean_le_008 = list(observed = max(abs(Nl$mean_d)), tolerance = 0.08, pass = all(abs(Nl$mean_d) <= 0.08)),
    C3c_null_t_test_p_gt_005 = list(observed = min(Nl$p_value), tolerance = 0.05, pass = all(Nl$p_value > 0.05)))
  wj(list(implicitMeasures_version = cfg$implicitMeasures_version, synthetic_data = TRUE,
          all_criteria_pass = all(vapply(crit, function(x) isTRUE(x$pass), TRUE)), criteria = crit,
          C4_operational = "evaluated outside the workflow from daemon run records (1-slot only; 2-slot not measured)"), "validation_report.json")
  wj(list(baseline = B, null = Nl, divergence_perr025 = div_hi, divergence_perr002 = div_lo), "summary_metrics.json")
}
render <- function() {
  D <- read.csv(locate("baseline_dscores.csv")); C <- read.csv(locate("baseline_correlations.csv"), check.names = FALSE)
  S <- read.csv(locate("error_outlier_sweep.csv")); Nl <- read.csv(locate("null_control.csv")); Bc <- read.csv(locate("cohort_baseline.csv"))
  cols <- c(d1 = "#4477aa", d2 = "#66ccee", d3 = "#228833", d4 = "#ccbb44", d5 = "#ee6677", d6 = "#aa3377")
  png(file.path(OUT, "dscore_algorithm_comparison.png"), 1600, 750, res = 150, type = "cairo"); par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  boxplot(dscore ~ factor(algorithm, ALGS), D, col = cols, xlab = "D-score algorithm", ylab = "participant D-score", main = "Baseline cohort (synthetic, N = 120)"); abline(h = 0, lty = 2)
  m <- as.matrix(C[, ALGS]); image(1:6, 1:6, m[, 6:1], col = hcl.colors(30, "Blues 3", rev = TRUE), zlim = c(min(m), 1), axes = FALSE, xlab = "", ylab = "", main = "Pearson r between algorithms")
  axis(1, 1:6, ALGS); axis(2, 1:6, rev(ALGS)); for (i in 1:6) for (j in 1:6) text(i, 7 - j, sprintf("%.3f", m[i, j]), cex = 0.7); dev.off()
  png(file.path(OUT, "error_rate_sensitivity.png"), 1600, 750, res = 150, type = "cairo"); par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  for (po in POUT) { sub <- S[S$p_out == po, ]
    plot(NA, xlim = range(PERR), ylim = range(S$mean_d) + c(-0.02, 0.02), xlab = "error rate p_err", ylab = "mean D-score", main = sprintf("Slow-outlier fraction p_out = %.2f", po))
    for (a in ALGS) { r <- sub[sub$algorithm == a, ]; lines(r$p_err, r$mean_d, type = "b", pch = 19, col = cols[a]) }
    legend("bottomleft", ALGS, col = cols, lty = 1, pch = 19, bty = "n", cex = 0.8, ncol = 3) }
  dev.off()
  png(file.path(OUT, "null_control_forest.png"), 1600, 750, res = 150, type = "cairo"); par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  plot(Nl$mean_d, 6:1, xlim = range(c(Nl$ci_low, Nl$ci_high, -0.1, 0.1)), pch = 19, col = cols, yaxt = "n", xlab = "mean D-score with 95% CI", ylab = "", main = "Zero-bias null cohort (synthetic)")
  segments(Nl$ci_low, 6:1, Nl$ci_high, 6:1, col = cols, lwd = 2); axis(2, 6:1, Nl$algorithm, las = 1); abline(v = 0, lty = 2); abline(v = c(-0.08, 0.08), lty = 3, col = "grey50")
  agg <- aggregate(latency ~ blockcode, Bc[Bc$correct == 1, ], mean)
  barplot(agg$latency[match(BLOCKS, agg$blockcode)], names.arg = sub("_", "\n", BLOCKS), col = c("#4477aa", "#4477aa", "#ee6677", "#ee6677"), ylab = "mean correct latency (ms)", main = "Synthetic baseline: latency by IAT block", cex.names = 0.8)
  dev.off()
  files <- c("config.json", "baseline_dscores.csv", "baseline_correlations.csv", "baseline_summary.csv", "error_outlier_sweep.csv", "null_dscores.csv", "null_control.csv",
             "summary_metrics.json", "validation_report.json", "dscore_algorithm_comparison.png", "error_rate_sensitivity.png", "null_control_forest.png")
  paths <- vapply(files, function(f) locate(f), "")
  tmp <- file.path(OUT, "bundle"); dir.create(tmp, showWarnings = FALSE); file.copy(paths, file.path(tmp, files), overwrite = TRUE)
  invisible(system2("tar", c("-czf", file.path(OUT, "results-bundle.tar.gz"), "-C", tmp, files)))
}
args <- commandArgs(trailingOnly = TRUE)
switch(args[1], generate = generate(), baseline = baseline(), sweep = sweep(), nullctl = nullctl(), aggregate = aggregate_all(), render = render(), stop("unknown mode"))
