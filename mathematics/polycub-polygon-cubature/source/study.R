# polyCub cubature study. All inputs are deterministic synthetic polygons and analytical integrands (seed 42 recorded, no RNG used).
suppressMessages({library(polyCub); library(spatstat.geom); library(jsonlite)})
OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
SEED <- 42; set.seed(SEED)
SIGMAS <- c(0.15, 0.30, 0.60); NGQ <- c(5, 10, 20, 40); EPS <- c(0.1, 0.05, 0.025, 0.0125)
CENTER <- c(0.5, 0.5)

locate <- function(name) {
  p <- file.path(OUT, name); if (file.exists(p)) return(p)
  hits <- list.files("inputs", pattern = paste0("^", gsub("\\.", "\\\\.", name), "$"), recursive = TRUE, full.names = TRUE)
  if (length(hits)) return(hits[1])
  stop("Missing input ", name)
}
gauss <- function(sigma) function(s) exp(-((s[,1]-CENTER[1])^2 + (s[,2]-CENTER[2])^2)/(2*sigma^2))/(2*pi*sigma^2)
one <- function(s) rep(1, nrow(s)); zero <- function(s) rep(0, nrow(s))
timed <- function(expr_fn, reps = 3) {
  t <- numeric(reps); v <- NA
  for (i in seq_len(reps)) { t0 <- proc.time()[["elapsed"]]; v <- expr_fn(); t[i] <- proc.time()[["elapsed"]] - t0 }
  list(value = v, seconds = median(t))
}
make_owin <- function(rings) owin(poly = lapply(rings, function(r) list(x = as.numeric(unlist(r$x)), y = as.numeric(unlist(r$y)))))
load_polys <- function() {
  meta <- fromJSON(locate("polygons_meta.json"), simplifyVector = FALSE)
  lapply(meta$polygons, function(p) list(name = p$name, area = p$exact_area, win = make_owin(p$rings)))
}

prepare <- function() {
  polys <- list(
    list(name = "square", exact_area = 1.0, rings = list(list(x = c(0,1,1,0), y = c(0,0,1,1)))),
    list(name = "L_shape", exact_area = 0.75, rings = list(list(x = c(0,1,1,.5,.5,0), y = c(0,0,.5,.5,1,1)))),
    list(name = "square_with_hole", exact_area = 0.75, rings = list(
      list(x = c(0,1,1,0), y = c(0,0,1,1)), list(x = c(.25,.25,.75,.75), y = c(.25,.75,.75,.25)))))
  for (p in polys) {
    w <- make_owin(p$rings)
    stopifnot(abs(area.owin(w) - p$exact_area) < 1e-12)
  }
  meta <- list(seed = SEED, data_note = "Synthetic deterministic polygons; no external data", center = CENTER,
               sigmas = SIGMAS, nGQ = NGQ, eps = EPS,
               polygons = lapply(polys, function(p) c(p, list(n_vertices = sum(sapply(p$rings, function(r) length(r$x))), n_rings = length(p$rings)))),
               versions = list(R = R.version.string, polyCub = as.character(packageVersion("polyCub")), spatstat.geom = as.character(packageVersion("spatstat.geom"))))
  write(toJSON(meta, auto_unbox = TRUE, pretty = TRUE, digits = NA), file.path(OUT, "polygons_meta.json"))
}

sv <- function() {
  rows <- list()
  for (p in load_polys()) for (s in SIGMAS) for (n in NGQ) {
    r <- timed(function() polyCub.SV(p$win, gauss(s), nGQ = n))
    rows[[length(rows)+1]] <- data.frame(method = "SV", polygon = p$name, sigma = s, parameter = n, parameter_name = "nGQ", value = r$value, seconds = r$seconds)
  }
  write.csv(do.call(rbind, rows), file.path(OUT, "sv_results.csv"), row.names = FALSE)
}

midpoint <- function() {
  rows <- list()
  for (p in load_polys()) for (s in SIGMAS) for (e in EPS) {
    r <- timed(function() polyCub.midpoint(p$win, gauss(s), eps = e))
    rows[[length(rows)+1]] <- data.frame(method = "midpoint", polygon = p$name, sigma = s, parameter = e, parameter_name = "eps", value = r$value, seconds = r$seconds)
  }
  write.csv(do.call(rbind, rows), file.path(OUT, "midpoint_results.csv"), row.names = FALSE)
}

iso_null <- function() {
  rows <- list(); nulls <- list()
  for (p in load_polys()) {
    for (s in SIGMAS) {
      r <- timed(function() polyCub.iso(p$win, gauss(s), center = CENTER))
      rows[[length(rows)+1]] <- data.frame(method = "iso", polygon = p$name, sigma = s, parameter = NA, parameter_name = "none", value = r$value, seconds = r$seconds)
    }
    for (fn in c("one", "zero")) {
      f <- get(fn)
      vals <- c(SV5 = polyCub.SV(p$win, f, nGQ = 5), SV40 = polyCub.SV(p$win, f, nGQ = 40),
                iso = polyCub.iso(p$win, f, center = CENTER), midpoint = polyCub.midpoint(p$win, f, eps = 0.0125))
      for (m in names(vals)) nulls[[length(nulls)+1]] <- data.frame(polygon = p$name, integrand = fn, method = m, value = vals[[m]], exact = ifelse(fn == "one", p$area, 0))
    }
  }
  write.csv(do.call(rbind, rows), file.path(OUT, "iso_results.csv"), row.names = FALSE)
  write.csv(do.call(rbind, nulls), file.path(OUT, "null_results.csv"), row.names = FALSE)
}

aggregate_validate <- function() {
  sv <- read.csv(locate("sv_results.csv")); mp <- read.csv(locate("midpoint_results.csv"))
  iso <- read.csv(locate("iso_results.csv")); nl <- read.csv(locate("null_results.csv"))
  ref <- iso[, c("polygon", "sigma", "value")]; names(ref)[3] <- "reference"
  all <- rbind(sv, mp, iso)
  all <- merge(all, ref, by = c("polygon", "sigma"))
  all$abs_error <- abs(all$value - all$reference); all$rel_error <- all$abs_error / abs(all$reference)
  all <- all[order(all$method, all$polygon, all$sigma, all$parameter), ]
  write.csv(all, file.path(OUT, "cubature_summary.csv"), row.names = FALSE)
  nl$abs_error <- abs(nl$value - nl$exact)
  write.csv(nl, file.path(OUT, "null_summary.csv"), row.names = FALSE)

  # C1: SV nGQ=40 vs iso, rel <= 1e-6
  c1 <- all[all$method == "SV" & all$parameter == 40, ]
  c1_max <- max(c1$rel_error)
  # C2: midpoint abs error decreasing monotonically with eps halving; rel <= 1e-2 at eps=0.0125
  mono <- list(); c2_fail <- character(0)
  for (p in unique(mp$polygon)) for (s in SIGMAS) {
    d <- all[all$method == "midpoint" & all$polygon == p & all$sigma == s, ]; d <- d[order(-d$parameter), ]
    ok <- all(diff(d$abs_error) < 0)
    mono[[length(mono)+1]] <- data.frame(polygon = p, sigma = s, monotone = ok, rel_error_finest = d$rel_error[nrow(d)])
    if (!ok) c2_fail <- c(c2_fail, paste(p, s))
  }
  mono <- do.call(rbind, mono)
  write.csv(mono, file.path(OUT, "midpoint_monotonicity.csv"), row.names = FALSE)
  c2_all_monotone <- all(mono$monotone); c2_max_finest <- max(mono$rel_error_finest)
  # C3: null
  one <- nl[nl$integrand == "one" & nl$method %in% c("SV5", "SV40", "iso"), ]; zero <- nl[nl$integrand == "zero", ]
  c3_one <- max(one$abs_error); c3_zero <- max(zero$abs_error)
  # C4: finite values
  finite <- all(is.finite(as.matrix(all[, c("value", "seconds", "abs_error", "rel_error")]))) && all(is.finite(nl$value))
  crit <- list(
    C1_sv40_vs_iso_rel_le_1e6 = list(observed_max_rel_error = c1_max, tolerance = 1e-6, pass = c1_max <= 1e-6),
    C2a_midpoint_monotone = list(all_monotone = c2_all_monotone, failing_cases = c2_fail, pass = c2_all_monotone),
    C2b_midpoint_finest_rel_le_1e2 = list(observed_max_rel_error = c2_max_finest, tolerance = 1e-2, pass = c2_max_finest <= 1e-2),
    C3a_const_one_abs_le_1e10 = list(observed_max_abs_error = c3_one, tolerance = 1e-10, pass = c3_one <= 1e-10),
    C3b_zero_abs_le_1e15 = list(observed_max_abs_error = c3_zero, tolerance = 1e-15, pass = c3_zero <= 1e-15),
    C4_no_nan_inf = list(pass = finite))
  status <- if (all(sapply(crit, function(c) isTRUE(c$pass)))) "PASS" else "PARTIAL"
  write(toJSON(list(status = status, criteria = crit, note = "Operational 1-slot vs 2-slot metrics are added by the collection step from the AkoFlow daemon."),
               auto_unbox = TRUE, pretty = TRUE, digits = NA), file.path(OUT, "validation_report.json"))
  bundle_files <- c("polygons_meta.json", "cubature_summary.csv", "null_summary.csv", "midpoint_monotonicity.csv", "validation_report.json")
}

render <- function() {
  polys <- load_polys(); all <- read.csv(locate("cubature_summary.csv"))
  cols <- c(square = "#4477aa", L_shape = "#ee6677", square_with_hole = "#228833")
  png(file.path(OUT, "fig1_polygon_domains.png"), 1500, 520, res = 130); par(mfrow = c(1, 3), mar = c(4, 4, 3, 1))
  g <- seq(-0.1, 1.1, length.out = 150); f <- gauss(0.30)
  z <- outer(g, g, function(x, y) f(cbind(x, y)))
  for (p in polys) {
    image(g, g, z, col = hcl.colors(40, "YlGnBu", rev = TRUE), xlab = "x", ylab = "y", main = sprintf("%s (area %.2f)", p$name, p$area), asp = 1)
    contour(g, g, z, add = TRUE, col = "grey40", drawlabels = FALSE)
    plot(p$win, add = TRUE, lwd = 3, border = "black")
  }
  dev.off()
  png(file.path(OUT, "fig2_convergence_curves.png"), 1500, 1000, res = 130); par(mfrow = c(2, 3), mar = c(4, 4.5, 3, 1))
  for (m in c("SV", "midpoint")) for (p in polys) {
    d <- all[all$method == m & all$polygon == p$name, ]
    plot(NA, xlim = range(d$parameter), ylim = c(1e-17, max(d$abs_error, 1e-3) * 2), log = "xy", xlab = ifelse(m == "SV", "nGQ", "eps"), ylab = "abs. error vs polyCub.iso", main = paste(m, p$name))
    for (i in seq_along(SIGMAS)) { dd <- d[d$sigma == SIGMAS[i], ]; dd$abs_error[dd$abs_error <= 0] <- 1e-17; lines(dd$parameter, dd$abs_error, type = "b", pch = 19, col = i + 1) }
    legend("bottomleft", paste("sigma", SIGMAS), col = 2:4, pch = 19, lty = 1, cex = 0.8)
  }
  dev.off()
  png(file.path(OUT, "fig3_error_vs_runtime.png"), 1000, 760, res = 130); par(mar = c(4.5, 4.5, 3, 1))
  d <- all[all$method %in% c("SV", "midpoint") & all$sigma == 0.30, ]; d$abs_error[d$abs_error <= 0] <- 1e-17
  plot(d$seconds, d$abs_error, log = "xy", pch = ifelse(d$method == "SV", 19, 17), col = cols[d$polygon], cex = 1.4,
       xlab = "median seconds per call", ylab = "abs. error vs polyCub.iso", main = "Accuracy versus cost (sigma = 0.30)")
  legend("topright", c(names(cols), "SV (circle)", "midpoint (triangle)"), col = c(cols, "black", "black"), pch = c(15, 15, 15, 19, 17), cex = 0.8)
  dev.off()
  files <- c("polygons_meta.json","sv_results.csv","midpoint_results.csv","iso_results.csv","null_results.csv","cubature_summary.csv","null_summary.csv","midpoint_monotonicity.csv","validation_report.json")
  stage <- file.path(tempdir(), "bundle"); dir.create(stage)
  for (f in files) file.copy(locate(f), file.path(stage, f))
  for (f in list.files(OUT, pattern = "png$")) file.copy(file.path(OUT, f), file.path(stage, f))
  system2("tar", c("-czf", file.path(OUT, "results-bundle.tar.gz"), "-C", stage, "."))
}

cmd <- commandArgs(TRUE)[1]
switch(cmd, prepare = prepare(), sv = sv(), midpoint = midpoint(), iso_null = iso_null(), aggregate = aggregate_validate(), render = render(), stop("unknown command"))
