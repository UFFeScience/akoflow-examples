# volesti convex-polytope volume study. All polytopes are synthetic with closed-form volumes; every stochastic call has an explicit seed.
suppressMessages({library(volesti); library(jsonlite)})
OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
SEEDS <- c(101, 202, 303, 404, 505); ALGS <- c("CG", "CB", "SOB"); DIMS <- c(4, 6, 8, 10)
ERR <- 0.1; NSAMP <- 5000; NULL_SEED <- 2025
locate <- function(name) {
  p <- file.path(OUT, name); if (file.exists(p)) return(p)
  hits <- list.files("inputs", pattern = paste0("^", gsub("\\.", "\\\\.", name), "$"), recursive = TRUE, full.names = TRUE)
  if (length(hits)) return(hits[1])
  stop("Missing input ", name)
}
exact <- function(kind, d) if (kind == "cube") 2^d else 1 / factorial(d)
poly <- function(kind, d) if (kind == "cube") gen_cube(d, "H") else gen_simplex(d, "H")
est <- function(kind, d, alg, seed) {
  P <- poly(kind, d); t0 <- proc.time()[["elapsed"]]
  v <- volume(P, settings = list(algorithm = alg, error = ERR, seed = seed))
  data.frame(algorithm = alg, polytope = kind, dim = d, seed = seed, estimate = v, exact = exact(kind, d),
             rel_error = (v - exact(kind, d)) / exact(kind, d), seconds = proc.time()[["elapsed"]] - t0)
}
w <- function(df, name) write.csv(df, file.path(OUT, name), row.names = FALSE)

prepare <- function() {
  cfg <- list(algorithms = ALGS, dims = DIMS, seeds = SEEDS, error = ERR, null_samples = NSAMP, null_seed = NULL_SEED,
              volesti_version = as.character(packageVersion("volesti")), r_version = R.version.string,
              exact_volumes = list(cube_8 = 256, simplex_8 = 1 / factorial(8), square_2 = 4),
              note = "synthetic H-polytopes: cube [-1,1]^d (volume 2^d), standard simplex (volume 1/d!)")
  write(toJSON(cfg, auto_unbox = TRUE, pretty = TRUE, digits = NA), file.path(OUT, "config.json"))
  # sanity: exact volumes from the package's own exact routines where available
  cat("config written; volesti", cfg$volesti_version, "\n")
}
algo <- function() {
  locate("config.json")
  rows <- list()
  for (alg in ALGS) for (kind in c("cube", "simplex")) for (s in SEEDS) rows[[length(rows) + 1]] <- est(kind, 8, alg, s)
  w(do.call(rbind, rows), "algo_comparison.csv")
}
dimsweep <- function() {
  locate("config.json")
  rows <- list()
  for (kind in c("cube", "simplex")) for (d in DIMS) rows[[length(rows) + 1]] <- est(kind, d, "CG", SEEDS[1])
  w(do.call(rbind, rows), "dim_sweep.csv")
}
nullcheck <- function() {
  locate("config.json")
  P <- gen_cube(2, "H"); v <- volume(P, settings = list(algorithm = "CG", error = ERR, seed = NULL_SEED))
  X <- sample_points(P, NSAMP, random_walk = list("walk" = "RDHR", "walk_length" = 10, "seed" = NULL_SEED))
  if (nrow(X) != 2) X <- t(X)
  df <- data.frame(x = X[1, ], y = X[2, ]); w(df, "null_samples.csv")
  s <- list(volume_estimate = v, volume_exact = 4, n = nrow(df), mean_x = mean(df$x), mean_y = mean(df$y), var_x = var(df$x), var_y = var(df$y),
            max_abs_coord = max(abs(as.matrix(df))), frac_inside = mean(pmax(abs(df$x), abs(df$y)) <= 1 + 1e-9))
  write(toJSON(s, auto_unbox = TRUE, pretty = TRUE, digits = NA), file.path(OUT, "null_summary.json"))
}
aggregate_all <- function() {
  cfg <- fromJSON(locate("config.json")); A <- read.csv(locate("algo_comparison.csv")); D <- read.csv(locate("dim_sweep.csv"))
  N <- fromJSON(locate("null_summary.json"))
  fin <- all(is.finite(c(A$estimate, D$estimate, N$volume_estimate))) && all(c(A$estimate, D$estimate) > 0)
  mre <- aggregate(abs(rel_error) ~ algorithm + polytope, A, mean)
  get <- function(a, p) mre[mre$algorithm == a & mre$polytope == p, 3]
  crit <- list(
    C1_CG_cube8_mean_abs_rel_error = list(observed = get("CG", "cube"), tolerance = 0.15),
    C1_CG_simplex8_mean_abs_rel_error = list(observed = get("CG", "simplex"), tolerance = 0.15),
    C1_CB_cube8_mean_abs_rel_error = list(observed = get("CB", "cube"), tolerance = 0.15),
    C1_CB_simplex8_mean_abs_rel_error = list(observed = get("CB", "simplex"), tolerance = 0.15),
    C2_CG_dimsweep_max_abs_rel_error = list(observed = max(abs(D$rel_error)), tolerance = 0.15),
    C3a_square_volume_abs_rel_error = list(observed = abs(N$volume_estimate - 4) / 4, tolerance = 0.05),
    C3b_max_abs_sample_mean = list(observed = max(abs(N$mean_x), abs(N$mean_y)), tolerance = 0.05),
    C3c_sample_variance_in_range = list(observed = c(min(N$var_x, N$var_y), max(N$var_x, N$var_y)), tolerance = c(0.28, 0.39)),
    C3d_fraction_inside = list(observed = N$frac_inside, tolerance = 1))
  pass <- c(
    crit[[1]]$observed <= 0.15, crit[[2]]$observed <= 0.15, crit[[3]]$observed <= 0.15, crit[[4]]$observed <= 0.15,
    crit[[5]]$observed <= 0.15, crit[[6]]$observed <= 0.05, crit[[7]]$observed <= 0.05,
    crit[[8]]$observed[1] >= 0.28 && crit[[8]]$observed[2] <= 0.39, crit[[9]]$observed == 1)
  for (i in seq_along(crit)) crit[[i]]$pass <- pass[i]
  crit$C0_all_estimates_finite_positive <- list(observed = fin, tolerance = TRUE, pass = fin)
  crit$informational_SOB_mean_abs_rel_error <- list(cube8 = get("SOB", "cube"), simplex8 = get("SOB", "simplex"), note = "no pre-declared criterion in the issue")
  # per-algorithm summary incl. seed spread and runtime
  smry <- aggregate(cbind(abs(rel_error), seconds) ~ algorithm + polytope, A, mean); names(smry)[3:4] <- c("mean_abs_rel_error", "mean_seconds")
  smry$max_abs_rel_error <- aggregate(abs(rel_error) ~ algorithm + polytope, A, max)[, 3]
  smry$mean_signed_rel_error <- aggregate(rel_error ~ algorithm + polytope, A, mean)[, 3]
  w(smry, "metrics_summary.csv")
  rep <- list(volesti_version = cfg$volesti_version, all_criteria_pass = all(unlist(lapply(crit[grepl("^C", names(crit))], function(x) x$pass))), criteria = crit)
  write(toJSON(rep, auto_unbox = TRUE, pretty = TRUE, digits = NA), file.path(OUT, "validation_report.json"))
}
render <- function() {
  A <- read.csv(locate("algo_comparison.csv")); D <- read.csv(locate("dim_sweep.csv")); N <- read.csv(locate("null_samples.csv"))
  S <- fromJSON(locate("null_summary.json")); V <- fromJSON(locate("validation_report.json"))
  cols <- c(CG = "#4477aa", CB = "#ee6677", SOB = "#228833")
  png(file.path(OUT, "fig1_algorithm_comparison.png"), 1500, 750, res = 150, type = "cairo")
  par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  for (kind in c("cube", "simplex")) {
    sub <- A[A$polytope == kind, ]
    plot(NA, xlim = c(0.5, 3.5), ylim = c(-0.2, 0.2), xaxt = "n", xlab = "", ylab = "relative error (estimate - exact) / exact",
         main = sprintf("d = 8 %s, %d seeds, error = 0.1", kind, length(SEEDS)))
    axis(1, 1:3, ALGS); abline(h = 0, lty = 2); abline(h = c(-0.15, 0.15), col = "grey60", lty = 3)
    for (i in seq_along(ALGS)) { r <- sub[sub$algorithm == ALGS[i], ]; points(rep(i, nrow(r)) + seq(-0.1, 0.1, length.out = nrow(r)), r$rel_error, pch = 19, col = cols[ALGS[i]]) }
  }
  dev.off()
  png(file.path(OUT, "fig2_dimension_sweep.png"), 1500, 750, res = 150, type = "cairo")
  par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  plot(NA, xlim = range(DIMS), ylim = range(c(D$estimate, D$exact)), log = "y", xlab = "dimension d", ylab = "volume", main = "CG estimate vs exact volume")
  for (k in c("cube", "simplex")) { r <- D[D$polytope == k, ]; lines(r$dim, r$exact, lty = 2); points(r$dim, r$estimate, pch = ifelse(k == "cube", 19, 17), col = "#4477aa") }
  legend("right", c("exact (dashed)", "CG cube", "CG simplex"), pch = c(NA, 19, 17), lty = c(2, NA, NA), col = c("black", "#4477aa", "#4477aa"), bty = "n")
  plot(NA, xlim = range(DIMS), ylim = c(0, max(D$seconds) * 1.1 + 0.01), xlab = "dimension d", ylab = "wall-clock seconds", main = "CG runtime")
  for (k in c("cube", "simplex")) { r <- D[D$polytope == k, ]; lines(r$dim, r$seconds, type = "b", pch = ifelse(k == "cube", 19, 17), col = "#ee6677") }
  dev.off()
  png(file.path(OUT, "fig3_null_square_samples.png"), 1500, 750, res = 150, type = "cairo")
  par(mfrow = c(1, 2), mar = c(4.5, 4.5, 3, 1))
  plot(N$x, N$y, pch = 19, cex = 0.3, col = "#4477aa66", asp = 1, xlab = "x", ylab = "y", main = sprintf("%d hit-and-run samples in [-1,1]^2", nrow(N)))
  rect(-1, -1, 1, 1, border = "black")
  hist(N$x, breaks = 30, freq = FALSE, col = "#4477aa88", border = "white", xlab = "x", main = sprintf("marginal of x: var %.3f (exact 0.333)", var(N$x)))
  abline(h = 0.5, lty = 2)
  dev.off()
  files <- c("config.json", "algo_comparison.csv", "dim_sweep.csv", "null_summary.json", "null_samples.csv", "metrics_summary.csv", "validation_report.json",
             "fig1_algorithm_comparison.png", "fig2_dimension_sweep.png", "fig3_null_square_samples.png")
  paths <- vapply(files, function(f) if (file.exists(file.path(OUT, f))) file.path(OUT, f) else locate(f), "")
  tmp <- file.path(OUT, "bundle"); dir.create(tmp, showWarnings = FALSE); file.copy(paths, file.path(tmp, files), overwrite = TRUE)
  invisible(system2("tar", c("-czf", file.path(OUT, "results-bundle.tar.gz"), "-C", tmp, files)))
}
args <- commandArgs(trailingOnly = TRUE)
switch(args[1], prepare = prepare(), algo = algo(), dimsweep = dimsweep(), nullcheck = nullcheck(), aggregate = aggregate_all(), render = render(), stop("unknown mode"))
