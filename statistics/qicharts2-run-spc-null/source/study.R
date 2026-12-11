# qicharts2 checks: Anhoj run-chart rules, Shewhart p/u/i spike detection and a constant-process null.
# Subcommands: generate, runchart, spc, constant, aggregate, render. Outputs go to ./outputs; dependency outputs are
# read from ./inputs (or ./outputs when produced by the same activity).
suppressMessages({library(qicharts2); library(ggplot2); library(jsonlite)})
OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
SEED <- 42; DELTAS <- c(0, 0.5, 1.5, 3.0); SPIKES <- c(15L, 30L)

locate <- function(name) {
  p <- file.path(OUT, name); if (file.exists(p)) return(p)
  hits <- list.files("inputs", pattern = paste0("^", gsub(".", "\\.", name, fixed = TRUE), "$"), recursive = TRUE, full.names = TRUE)
  if (length(hits) == 0) stop(paste("Missing input", name))
  hits[1]
}
wcsv <- function(df, name) write.csv(df, file.path(OUT, name), row.names = FALSE, quote = TRUE)
rcsv <- function(name) read.csv(locate(name), stringsAsFactors = FALSE)
fmt <- function(x) format(x, digits = 15, scientific = FALSE, trim = TRUE)

generate <- function() {
  set.seed(SEED)
  z <- rnorm(48)
  run <- do.call(rbind, lapply(DELTAS, function(d) data.frame(delta_sigma = d, period = 1:48, y = 50 + z + d * (1:48 > 24))))
  wcsv(run, "run_shift_series.csv")
  n_p <- rep(100L, 40); k_p <- rbinom(40, 100, 0.10); k_p[SPIKES] <- round(100 * (0.10 + 4 * sqrt(0.10 * 0.90 / 100)))
  k_u <- rpois(40, 2.5); k_u[SPIKES] <- round(2.5 + 4 * sqrt(2.5))
  y_i <- rnorm(40, 50, 2); y_i[SPIKES] <- y_i[SPIKES] + 8
  spc <- rbind(data.frame(chart = "p", period = 1:40, y = k_p, n = n_p), data.frame(chart = "u", period = 1:40, y = k_u, n = 1L),
               data.frame(chart = "i", period = 1:40, y = y_i, n = 1L))
  wcsv(spc, "spc_p_u_i_series.csv")
  wcsv(data.frame(period = 1:40, y = 10.0), "constant_null_series.csv")
  write_json(list(seed = SEED, deltas_sigma = DELTAS, spike_periods = SPIKES, p0 = 0.10, u0 = 2.5, i_mu0 = 50, i_sigma0 = 2, run_baseline = 50, run_sigma = 1,
                  r_version = R.version.string, qicharts2 = as.character(packageVersion("qicharts2"))), file.path(OUT, "generator.json"), auto_unbox = TRUE, pretty = TRUE, digits = NA)
}

runchart <- function() {
  d <- rcsv("run_shift_series.csv"); rows <- list()
  for (delta in DELTAS) {
    s <- d[d$delta_sigma == delta, ]
    r <- qic(s$period, s$y, chart = "run", return.data = TRUE)
    rows[[length(rows) + 1]] <- data.frame(delta_sigma = delta, runs_signal = as.character(unique(r$runs.signal)), longest_run = unique(r$longest.run),
                                           longest_run_max = unique(r$longest.run.max), n_crossings = unique(r$n.crossings), n_crossings_min = unique(r$n.crossings.min))
  }
  wcsv(do.call(rbind, rows), "run-chart-metrics.csv")
}

spc <- function() {
  d <- rcsv("spc_p_u_i_series.csv"); truth <- c(p = 0.10, u = 2.5, i = 50); rows <- list()
  for (ch in c("p", "u", "i")) {
    s <- d[d$chart == ch, ]
    r <- if (ch == "i") qic(s$period, s$y, chart = "i", return.data = TRUE) else qic(s$period, s$y, n = s$n, chart = ch, return.data = TRUE)
    rx <- if (ch == "i") qic(s$period, s$y, chart = "i", exclude = SPIKES, return.data = TRUE) else qic(s$period, s$y, n = s$n, chart = ch, exclude = SPIKES, return.data = TRUE)
    flagged <- which(r$sigma.signal)
    cl <- unique(r$cl); clx <- unique(rx$cl)
    rows[[length(rows) + 1]] <- data.frame(chart = ch, flagged_periods = paste(flagged, collapse = " "), spikes_flagged = all(SPIKES %in% flagged), n_flagged = length(flagged),
                                           cl_overall = cl, cl_excluding_spikes = clx, truth = truth[[ch]], rel_err_overall = abs(cl - truth[[ch]]) / truth[[ch]],
                                           rel_err_excluding_spikes = abs(clx - truth[[ch]]) / truth[[ch]], spikes_flagged_when_excluded = all(SPIKES %in% which(rx$sigma.signal)))
  }
  wcsv(do.call(rbind, rows), "spc-chart-metrics.csv")
  # Supplementary: the same design repeated over 200 further seeds, to separate sampling variation from package behaviour.
  reps <- list()
  for (sd in 1001:1200) {
    set.seed(sd)
    kp <- rbinom(40, 100, 0.10); kp[SPIKES] <- round(100 * (0.10 + 4 * sqrt(0.10 * 0.90 / 100)))
    ku <- rpois(40, 2.5); ku[SPIKES] <- round(2.5 + 4 * sqrt(2.5))
    yi <- rnorm(40, 50, 2); yi[SPIKES] <- yi[SPIKES] + 8
    for (ch in c("p", "u", "i")) {
      y <- switch(ch, p = kp, u = ku, i = yi); n <- if (ch == "p") rep(100L, 40) else rep(1L, 40)
      r <- if (ch == "i") qic(1:40, y, chart = "i", return.data = TRUE) else qic(1:40, y, n = n, chart = ch, return.data = TRUE)
      rx <- if (ch == "i") qic(1:40, y, chart = "i", exclude = SPIKES, return.data = TRUE) else qic(1:40, y, n = n, chart = ch, exclude = SPIKES, return.data = TRUE)
      reps[[length(reps) + 1]] <- data.frame(seed = sd, chart = ch, spikes_flagged = all(SPIKES %in% which(r$sigma.signal)),
        rel_err_overall = abs(unique(r$cl) - truth[[ch]]) / truth[[ch]], rel_err_excluding_spikes = abs(unique(rx$cl) - truth[[ch]]) / truth[[ch]])
    }
  }
  wcsv(do.call(rbind, reps), "spc-replicates.csv")
}

constant <- function() {
  d <- rcsv("constant_null_series.csv")
  ri <- qic(d$period, d$y, chart = "i", return.data = TRUE); rr <- qic(d$period, d$y, chart = "run", return.data = TRUE)
  width <- ri$ucl - ri$lcl
  wcsv(data.frame(quantity = c("i_sigma_signal_any", "i_runs_signal", "run_runs_signal", "run_longest_run", "run_n_crossings", "max_abs_cl_minus_10",
                               "max_ucl_minus_lcl", "n_na_ucl_minus_lcl", "n_na_run_runs_signal"),
                  value = c(as.character(any(ri$sigma.signal, na.rm = TRUE)), as.character(unique(ri$runs.signal)), as.character(unique(rr$runs.signal)),
                            as.character(unique(rr$longest.run)), as.character(unique(rr$n.crossings)), fmt(max(abs(ri$cl - 10))),
                            fmt(suppressWarnings(max(width, na.rm = TRUE))), as.character(sum(is.na(width))), as.character(sum(is.na(rr$runs.signal))))),
       "constant-null-metrics.csv")
}

agg_checks <- function() {
  rc <- rcsv("run-chart-metrics.csv"); sp <- rcsv("spc-chart-metrics.csv"); cn <- rcsv("constant-null-metrics.csv")
  cv <- setNames(cn$value, cn$quantity); checks <- list()
  add <- function(id, text, ok, detail) checks[[length(checks) + 1]] <<- list(id = id, criterion = text, passed = isTRUE(ok), observed = detail)
  r0 <- rc[rc$delta_sigma == 0, ]; r3 <- rc[rc$delta_sigma == 3, ]
  add("C1", "run chart: no signal at delta 0; signal at delta 3 sigma with longest run above its maximum or crossings below their minimum; longest run strictly larger than at delta 0",
      !as.logical(r0$runs_signal) && as.logical(r3$runs_signal) && (r3$longest_run > r3$longest_run_max || r3$n_crossings < r3$n_crossings_min) && r3$longest_run > r0$longest_run,
      paste0("delta 0: signal ", r0$runs_signal, ", longest run ", r0$longest_run, " (max ", r0$longest_run_max, "), crossings ", r0$n_crossings, " (min ", r0$n_crossings_min,
             "); delta 3: signal ", r3$runs_signal, ", longest run ", r3$longest_run, " (max ", r3$longest_run_max, "), crossings ", r3$n_crossings, " (min ", r3$n_crossings_min, ")"))
  ok_spike <- all(as.logical(sp$spikes_flagged)); ok_cl <- all(sp$rel_err_overall <= 0.08 | sp$rel_err_excluding_spikes <= 0.05)
  add("C2", "p, u and i charts flag both planted spikes, and each centerline is within 8% overall or 5% with the spikes excluded", ok_spike && ok_cl,
      paste(sprintf("%s: flagged [%s], centerline error %.2f%% overall / %.2f%% excluding spikes", sp$chart, sp$flagged_periods, 100 * sp$rel_err_overall, 100 * sp$rel_err_excluding_spikes), collapse = "; "))
  null_ok <- identical(cv[["i_sigma_signal_any"]], "FALSE") && identical(cv[["run_runs_signal"]], "FALSE") && identical(cv[["i_runs_signal"]], "FALSE") &&
    !is.na(suppressWarnings(as.numeric(cv[["max_ucl_minus_lcl"]]))) && is.finite(as.numeric(cv[["max_ucl_minus_lcl"]])) && as.numeric(cv[["max_ucl_minus_lcl"]]) <= 1e-12 && as.numeric(cv[["max_abs_cl_minus_10"]]) <= 1e-12
  add("C3", "constant series: no sigma or runs signal, control-limit width at most 1e-12 and centerline within 1e-12 of 10", null_ok,
      paste0("sigma signal any: ", cv[["i_sigma_signal_any"]], "; i-chart runs.signal: ", cv[["i_runs_signal"]], "; run-chart runs.signal: ", cv[["run_runs_signal"]],
             "; max |CL - 10| = ", cv[["max_abs_cl_minus_10"]], "; UCL - LCL defined for ", 40 - as.integer(cv[["n_na_ucl_minus_lcl"]]), " of 40 periods (NA elsewhere)"))
  files <- c("run_shift_series.csv", "spc_p_u_i_series.csv", "constant_null_series.csv", "generator.json", "run-chart-metrics.csv", "spc-chart-metrics.csv", "constant-null-metrics.csv", "spc-replicates.csv")
  add("C4", "all result tables are non-empty", all(file.info(sapply(files, locate))$size > 0), paste(length(files), "files"))
  rp <- rcsv("spc-replicates.csv")
  supp <- lapply(c("p", "u", "i"), function(ch) { x <- rp[rp$chart == ch, ]; list(chart = ch, n_seeds = nrow(x), fraction_spikes_flagged = mean(as.logical(x$spikes_flagged)),
    fraction_centerline_ok = mean(x$rel_err_overall <= 0.08 | x$rel_err_excluding_spikes <= 0.05), median_rel_err_overall = median(x$rel_err_overall)) })
  write_json(list(checks = checks, supplementary_replicates = supp, all_passed = all(sapply(checks, function(c) c$passed))), file.path(OUT, "validation-report.json"), auto_unbox = TRUE, pretty = TRUE)
  cat(paste(sapply(checks, function(c) paste0(c$id, "=", c$passed)), collapse = " "), "\n")
}

render <- function() {
  d <- rcsv("run_shift_series.csv"); rc <- rcsv("run-chart-metrics.csv"); sp <- rcsv("spc_p_u_i_series.csv")
  p1 <- ggplot(d, aes(period, y)) + geom_line(colour = "#4477aa") + geom_point(size = 0.8) + facet_wrap(~ paste0("shift = ", delta_sigma, " sigma"), ncol = 2) +
    geom_hline(data = stats::aggregate(y ~ delta_sigma, d, median), aes(yintercept = y), linetype = "dashed") + labs(x = "period", y = "value", title = "Run charts with a planted step shift at period 25 (dashed: median)") + theme_minimal()
  ggsave(file.path(OUT, "run-shift-sweep.png"), p1, width = 9, height = 6, dpi = 120, type = "cairo")
  plots <- lapply(c("p", "u", "i"), function(ch) { s <- sp[sp$chart == ch, ]; r <- if (ch == "i") qic(s$period, s$y, chart = "i", return.data = TRUE) else qic(s$period, s$y, n = s$n, chart = ch, return.data = TRUE)
    data.frame(chart = ch, period = r$x, value = r$y, cl = r$cl, lcl = r$lcl, ucl = r$ucl, signal = r$sigma.signal) })
  all <- do.call(rbind, plots)
  p2 <- ggplot(all, aes(period, value)) + geom_ribbon(aes(ymin = lcl, ymax = ucl), fill = "#cccccc", alpha = 0.5) + geom_line(colour = "#4477aa") + geom_point(aes(colour = signal), size = 1.6) +
    geom_line(aes(y = cl), linetype = "dashed") + scale_colour_manual(values = c(`FALSE` = "black", `TRUE` = "#ee6677")) + facet_wrap(~ chart, ncol = 1, scales = "free_y") +
    labs(x = "period", y = "value", title = "Shewhart p, u and i charts: planted spikes at periods 15 and 30 (red: sigma signal)") + theme_minimal()
  ggsave(file.path(OUT, "spc-charts.png"), p2, width = 9, height = 8, dpi = 120, type = "cairo")
  files <- c("run_shift_series.csv", "spc_p_u_i_series.csv", "constant_null_series.csv", "generator.json", "run-chart-metrics.csv", "spc-chart-metrics.csv", "constant-null-metrics.csv", "spc-replicates.csv", "validation-report.json", "run-shift-sweep.png", "spc-charts.png")
  for (f in files) if (!file.exists(file.path(OUT, f))) file.copy(locate(f), file.path(OUT, f))
  system2("tar", c("--sort=name", "--mtime=@0", "--owner=0", "--group=0", "--numeric-owner", "-cf", "/tmp/bundle.tar", "-C", OUT, files))
  system2("sh", c("-c", shQuote(paste0("gzip -n -9 -c /tmp/bundle.tar > ", file.path(OUT, "results-bundle.tar.gz")))))
}

cmd <- commandArgs(trailingOnly = TRUE)[1]
switch(cmd, generate = generate(), runchart = runchart(), spc = spc(), constant = constant(), aggregate = agg_checks(), render = render())
