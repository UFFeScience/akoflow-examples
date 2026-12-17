# registr incomplete-curve registration study. ALL curves are SYNTHETIC with known inverse warps; every random draw is seeded.
suppressMessages({library(registr); library(ggplot2); library(jsonlite)})
OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
SEED <- 20261210; N <- 30; D <- 50; AMAX <- 0.6
FTRUNC <- c(0, 0.15, 0.30, 0.45); LAMBDAS <- c(0, 0.025, 0.1, 0.5); LAMBDA_DEFAULT <- 0.025
locate <- function(name) {
  p <- file.path(OUT, name); if (file.exists(p)) return(p)
  hits <- list.files("inputs", pattern = paste0("^", gsub("\\.", "\\\\.", name), "$"), recursive = TRUE, full.names = TRUE)
  if (length(hits)) return(hits[1]); stop("Missing input ", name)
}
w <- function(df, name) write.csv(df, file.path(OUT, name), row.names = FALSE)
wj <- function(x, name) write(toJSON(x, auto_unbox = TRUE, pretty = TRUE, digits = NA, na = "null"), file.path(OUT, name))
mu <- function(t) exp(-((t - 0.3) / 0.08)^2) + 0.7 * exp(-((t - 0.7) / 0.08)^2)
hinv <- function(t, a) t + a * t * (1 - t)  # monotone on [0,1] for |a| < 1

make_dataset <- function(family, ftrunc, null_warp, seed) {
  set.seed(seed); grid <- seq(0, 1, length.out = D)
  a <- if (null_warp) rep(0, N) else runif(N, -AMAX, AMAX)
  amp <- rnorm(N, 1, 0.15); u <- runif(N, 0.5, 1.5)
  rows <- lapply(seq_len(N), function(i) {
    tmax <- 1 - min(0.9, ftrunc * u[i]); t <- grid[grid <= tmax + 1e-12]
    s <- mu(hinv(t, a[i]))
    value <- if (family == "gaussian") amp[i] * s + rnorm(length(t), 0, 0.08) else rbinom(length(t), 1, plogis(4 * (amp[i] * s - 0.35)))
    data.frame(id = i, index = t, value = value, true_tstar = hinv(t, a[i]), a = a[i])
  })
  do.call(rbind, rows)
}

generate <- function() {
  sets <- list(); k <- 0
  for (f in FTRUNC) { k <- k + 1; sets[[sprintf("gaussian_f%.2f", f)]] <- make_dataset("gaussian", f, FALSE, SEED + k) }
  sets[["binomial_f0.30"]] <- make_dataset("binomial", 0.30, FALSE, SEED + 11)
  sets[["gaussian_null"]] <- make_dataset("gaussian", 0, TRUE, SEED + 21)
  sets[["binomial_null"]] <- make_dataset("binomial", 0, TRUE, SEED + 22)
  saveRDS(sets, file.path(OUT, "simulated_curves.rds"))
  gt <- do.call(rbind, lapply(names(sets), function(n) cbind(dataset = n, sets[[n]])))
  w(gt, "ground_truth_warps.csv")
  cat("generated", length(sets), "synthetic datasets\n")
}

fit <- function(df, family, incompleteness, lambda) {
  Y <- df[, c("id", "index", "value")]
  t0 <- proc.time()[["elapsed"]]
  r <- tryCatch(suppressMessages(suppressWarnings(register_fpca(Y = Y, Kt = 8, Kh = 4, family = family,
         incompleteness = incompleteness, lambda_inc = lambda, npc = 2, max_iterations = 10,
         fpca_seed = SEED, cores = 1L, verbose = 0))), error = function(e) e)
  el <- proc.time()[["elapsed"]] - t0
  if (inherits(r, "error")) return(list(ok = FALSE, msg = conditionMessage(r), seconds = el))
  est <- as.data.frame(r$Y)[, c("id", "index", "t_hat")]
  m <- merge(df, est, by = c("id", "index"))
  list(ok = TRUE, est = m, seconds = el, msg = "")
}

align_mse <- function(m, family) {
  if (family != "gaussian") return(NA_real_)
  common <- seq(0, min(tapply(m$index, m$id, max)), length.out = 40)
  v <- function(col) { M <- sapply(split(m, m$id), function(d) approx(d[[col]], d$value, xout = common, rule = 2, ties = mean)$y); mean(apply(M, 1, var)) }
  c(raw = v("index"), reg = v("t_hat"))
}

summ <- function(m, family) {
  per <- sapply(split(m, m$id), function(d) sqrt(mean((d$t_hat - d$true_tstar)^2)))
  sup <- max(abs(m$t_hat - m$true_tstar)); am <- align_mse(m, family)
  data.frame(warp_rmse = mean(per), warp_rmse_sd = sd(per), sup_dev = sup,
             mse_unregistered = if (all(is.na(am))) NA else am[["raw"]],
             mse_registered = if (all(is.na(am))) NA else am[["reg"]])
}

row_of <- function(label, family, f, inc, lambda, res) {
  base <- data.frame(dataset = label, family = family, f_trunc = f, incompleteness = if (is.null(inc)) "none" else inc,
                     lambda_inc = if (is.null(lambda)) NA else lambda, seconds = round(res$seconds, 3), status = if (res$ok) "ok" else "error",
                     error = res$msg)
  if (res$ok) cbind(base, summ(res$est, family)) else cbind(base, data.frame(warp_rmse = NA, warp_rmse_sd = NA, sup_dev = NA, mse_unregistered = NA, mse_registered = NA))
}

compare <- function() {
  sets <- readRDS(locate("simulated_curves.rds")); rows <- list(); keep <- list()
  for (lab in c("gaussian_f0.30", "binomial_f0.30")) {
    fam <- sub("_.*", "", lab)
    for (inc in list(NULL, "trailing", "full")) {
      lam <- if (is.null(inc)) NULL else LAMBDA_DEFAULT
      res <- fit(sets[[lab]], fam, inc, lam)
      rows[[length(rows) + 1]] <- row_of(lab, fam, 0.30, inc, lam, res)
      if (res$ok) keep[[paste(lab, if (is.null(inc)) "none" else inc)]] <- res$est
      cat(lab, if (is.null(inc)) "none" else inc, "done\n")
    }
  }
  w(do.call(rbind, rows), "complete_vs_incomplete.csv"); saveRDS(keep, file.path(OUT, "complete_vs_incomplete_fits.rds"))
}

sweep <- function() {
  sets <- readRDS(locate("simulated_curves.rds")); rows <- list()
  for (f in FTRUNC) {
    lab <- sprintf("gaussian_f%.2f", f)
    res <- fit(sets[[lab]], "gaussian", NULL, NULL); rows[[length(rows) + 1]] <- row_of(lab, "gaussian", f, NULL, NULL, res)
    for (lam in LAMBDAS) {
      res <- fit(sets[[lab]], "gaussian", "trailing", lam)
      rows[[length(rows) + 1]] <- row_of(lab, "gaussian", f, "trailing", lam, res)
      cat(lab, "lambda", lam, res$ok, "\n")
    }
  }
  w(do.call(rbind, rows), "penalty_truncation_sweep.csv")
}

nullctl <- function() {
  sets <- readRDS(locate("simulated_curves.rds")); rows <- list(); keep <- list()
  for (lab in c("gaussian_null", "binomial_null")) {
    fam <- sub("_.*", "", lab)
    res <- fit(sets[[lab]], fam, NULL, NULL); rows[[length(rows) + 1]] <- row_of(lab, fam, 0, NULL, NULL, res)
    if (res$ok) keep[[lab]] <- res$est
  }
  w(do.call(rbind, rows), "aligned_null.csv"); saveRDS(keep, file.path(OUT, "aligned_null_fits.rds"))
}

aggregate_all <- function() {
  cv <- read.csv(locate("complete_vs_incomplete.csv")); sw <- read.csv(locate("penalty_truncation_sweep.csv")); nl <- read.csv(locate("aligned_null.csv"))
  g <- cv[cv$family == "gaussian", ]
  r_none <- g$warp_rmse[g$incompleteness == "none"]; r_tr <- g$warp_rmse[g$incompleteness == "trailing"]
  red <- 1 - r_tr / r_none
  tr <- sw[sw$incompleteness == "trailing" & sw$status == "ok", ]
  best15 <- tr[tr$f_trunc == 0.15, ]; best15 <- best15[which.min(best15$warp_rmse), ]
  full0 <- sw[sw$f_trunc == 0 & sw$incompleteness == "none", ]
  gn <- nl[nl$family == "gaussian", ]
  c1 <- isTRUE(red >= 0.20)
  c2 <- isTRUE(full0$warp_rmse <= 0.08 && best15$warp_rmse <= 0.08 && full0$mse_registered < full0$mse_unregistered && best15$mse_registered < best15$mse_unregistered)
  c3 <- isTRUE(gn$warp_rmse <= 0.06 && gn$sup_dev <= 0.12)
  summary <- data.frame(metric = c("gaussian_f030_rmse_none", "gaussian_f030_rmse_trailing", "gaussian_f030_rmse_full", "rmse_reduction_trailing_vs_none",
                                   "binomial_f030_rmse_none", "binomial_f030_rmse_trailing", "binomial_f030_rmse_full",
                                   "f000_rmse_none", "f000_mse_unregistered", "f000_mse_registered", "f015_best_lambda", "f015_best_rmse",
                                   "f015_mse_unregistered", "f015_mse_registered", "null_gaussian_rmse", "null_gaussian_sup_dev",
                                   "null_binomial_rmse", "null_binomial_sup_dev", "sweep_fits_ok", "sweep_fits_total"),
                        value = c(r_none, r_tr, g$warp_rmse[g$incompleteness == "full"], red,
                                  cv$warp_rmse[cv$family == "binomial" & cv$incompleteness == "none"], cv$warp_rmse[cv$family == "binomial" & cv$incompleteness == "trailing"], cv$warp_rmse[cv$family == "binomial" & cv$incompleteness == "full"],
                                  full0$warp_rmse, full0$mse_unregistered, full0$mse_registered, best15$lambda_inc, best15$warp_rmse,
                                  best15$mse_unregistered, best15$mse_registered, gn$warp_rmse, gn$sup_dev,
                                  nl$warp_rmse[nl$family == "binomial"], nl$sup_dev[nl$family == "binomial"], sum(sw$status == "ok"), nrow(sw)))
  w(summary, "summary_metrics.csv")
  nan_free <- !any(is.nan(summary$value))
  wj(list(data = "synthetic (seeded); not real measurements", registr_version = as.character(packageVersion("registr")),
          criteria = list(C1_incomplete_improvement = list(pass = c1, threshold = ">= 20% RMSE reduction", observed_reduction = red),
                          C2_warp_accuracy = list(pass = c2, threshold = "RMSE <= 0.08 at f=0 and f=0.15 (best lambda) and registered MSE < unregistered", f0_rmse = full0$warp_rmse, f015_rmse = best15$warp_rmse),
                          C3_aligned_null = list(pass = c3, threshold = "mean RMSE <= 0.06 and sup <= 0.12 (gaussian null)", rmse = gn$warp_rmse, sup = gn$sup_dev),
                          C4_nan_free_summary = list(pass = nan_free))), "validation_report.json")
  cat("C1", c1, "C2", c2, "C3", c3, "\n")
}

render <- function() {
  theme_set(theme_minimal(base_size = 12))
  sets <- readRDS(locate("simulated_curves.rds")); fits <- readRDS(locate("complete_vs_incomplete_fits.rds"))
  nf <- readRDS(locate("aligned_null_fits.rds")); sw <- read.csv(locate("penalty_truncation_sweep.csv")); cv <- read.csv(locate("complete_vs_incomplete.csv"))
  ft <- fits[["gaussian_f0.30 trailing"]]
  d <- rbind(data.frame(ft, panel = "Observed time (unregistered)", x = ft$index), data.frame(ft, panel = "Estimated template time (trailing registration)", x = ft$t_hat))
  p <- ggplot(d, aes(x, value, group = id, colour = factor(id))) + geom_line(alpha = .6, show.legend = FALSE) + facet_wrap(~panel, ncol = 1) +
    labs(title = "Synthetic Gaussian curves, 30% trailing truncation", subtitle = "SYNTHETIC data: registr::register_fpca(incompleteness = \"trailing\")", x = "t", y = "y")
  ggsave(file.path(OUT, "curves_before_after_registration.png"), p, width = 8, height = 7, dpi = 120)
  tr <- sw[sw$incompleteness == "trailing", ]
  p <- ggplot(tr, aes(factor(lambda_inc), factor(f_trunc), fill = warp_rmse)) + geom_tile() + geom_text(aes(label = ifelse(is.na(warp_rmse), "fail", sprintf("%.3f", warp_rmse)))) +
    scale_fill_viridis_c(na.value = "grey80") + labs(title = "Warp-recovery RMSE (trailing incompleteness)", subtitle = "SYNTHETIC Gaussian curves, N = 30", x = "lambda_inc", y = "truncation fraction", fill = "RMSE")
  ggsave(file.path(OUT, "warp_recovery_heatmap.png"), p, width = 7, height = 5, dpi = 120)
  nd <- do.call(rbind, lapply(names(nf), function(n) cbind(nf[[n]], dataset = n)))
  p <- ggplot(nd, aes(index, t_hat - index, group = id)) + geom_line(alpha = .5) + facet_wrap(~dataset) + geom_hline(yintercept = c(-.12, .12), linetype = 2, colour = "red") +
    labs(title = "Phase-aligned null: estimated minus identity warp", subtitle = "SYNTHETIC identity-warped curves; dashed = +/-0.12 bound", x = "t", y = "h_hat^-1(t) - t")
  ggsave(file.path(OUT, "aligned_null_warps.png"), p, width = 8, height = 4.5, dpi = 120)
  wd <- do.call(rbind, lapply(names(fits), function(n) cbind(fits[[n]], fit = n)))
  p <- ggplot(wd, aes(true_tstar, t_hat)) + geom_point(alpha = .15, size = .6) + geom_abline(colour = "red") + facet_wrap(~fit, ncol = 3) +
    labs(title = "True vs estimated inverse warp, 30% truncation", subtitle = "SYNTHETIC data", x = "true h^-1(t)", y = "estimated h^-1(t)")
  ggsave(file.path(OUT, "true_vs_estimated_warps.png"), p, width = 10, height = 6.5, dpi = 110)
  s <- sw[sw$status == "ok", ]
  p <- ggplot(s, aes(f_trunc, warp_rmse, colour = ifelse(incompleteness == "none", "none (complete-domain)", paste("trailing, lambda", lambda_inc)))) + geom_line() + geom_point() +
    labs(title = "Warp RMSE vs truncation", subtitle = "SYNTHETIC Gaussian curves", x = "truncation fraction", y = "warp RMSE", colour = "method")
  ggsave(file.path(OUT, "rmse_vs_truncation.png"), p, width = 8, height = 5, dpi = 120)
  files <- c("simulated_curves.rds", "ground_truth_warps.csv", "complete_vs_incomplete.csv", "penalty_truncation_sweep.csv", "aligned_null.csv",
             "summary_metrics.csv", "validation_report.json", "curves_before_after_registration.png", "warp_recovery_heatmap.png",
             "aligned_null_warps.png", "true_vs_estimated_warps.png", "rmse_vs_truncation.png")
  paths <- vapply(files, function(f) { p <- file.path(OUT, f); if (file.exists(p)) p else locate(f) }, "")
  tmp <- file.path(OUT, "bundle"); dir.create(tmp, showWarnings = FALSE); file.copy(paths, file.path(tmp, files), overwrite = TRUE)
  invisible(system2("tar", c("-czf", file.path(OUT, "results-bundle.tar.gz"), "-C", tmp, files)))
  cat("rendered\n")
}

args <- commandArgs(trailingOnly = TRUE)
switch(args[1], generate = generate(), compare = compare(), sweep = sweep(), nullctl = nullctl(), aggregate = aggregate_all(), render = render(), stop("unknown mode"))
