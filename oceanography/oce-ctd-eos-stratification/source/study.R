# oce CTD EOS / stratification study. Synthetic profiles are labelled synthetic; ctd is the dataset shipped in oce (GPL).
suppressPackageStartupMessages(library(oce))
OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
ZML <- c(5, 10, 20, 30); H <- 3; DT <- 8; DS <- 1.5; LAT <- 45
Z <- seq(0, 100, by = 0.5)
locate <- function(name) {
  f <- file.path(OUT, name); if (file.exists(f)) return(f)
  hits <- list.files("inputs", pattern = paste0("^", name, "$"), recursive = TRUE, full.names = TRUE)
  if (length(hits) == 0) stop("Missing input ", name); hits[1]
}
rd <- function(name) read.csv(locate(name))
wr <- function(df, name) write.csv(df, file.path(OUT, name), row.names = FALSE, quote = FALSE)
wj <- function(lst, name) writeLines(jsonlite_free(lst), file.path(OUT, name))
jsonlite_free <- function(x) {
  enc <- function(v) {
    if (is.list(v)) {
      if (!is.null(names(v))) paste0("{", paste0('"', names(v), '":', vapply(v, enc, ""), collapse = ","), "}")
      else paste0("[", paste(vapply(v, enc, ""), collapse = ","), "]")
    } else if (is.logical(v) && length(v) == 1) tolower(as.character(v))
    else if (is.character(v) && length(v) == 1) paste0('"', v, '"')
    else if (length(v) == 1) sprintf("%.12g", v)
    else paste0("[", paste(vapply(as.list(v), enc, ""), collapse = ","), "]")
  }
  enc(x)
}
mkctd <- function(S, T, p) as.ctd(salinity = S, temperature = T, pressure = p, longitude = -63.5, latitude = LAT)
diag3 <- function(ctd, eos, smooth = FALSE) {
  list(theta = swTheta(ctd, eos = eos), sigmaTheta = swSigmaTheta(ctd, eos = eos), N2 = if (smooth) swN2(ctd[["pressure"]], swSigmaTheta(ctd, eos = eos), derivs = "smoothing", df = 18) else swN2(ctd[["pressure"]], swSigmaTheta(ctd, eos = eos), derivs = "simple"))
}
prof <- function(zml) {
  w <- 0.5 * (1 - tanh((Z - zml) / H))
  data.frame(zml = zml, depth = Z, pressure = swPressure(Z, LAT), temperature = 6 + DT * w, salinity = 35 - DS * w)
}
prepare <- function() {
  data(ctd, package = "oce")
  wr(data.frame(pressure = ctd[["pressure"]], salinity = ctd[["salinity"]], temperature = ctd[["temperature"]]), "ctd_input.csv")
  wr(do.call(rbind, lapply(ZML, prof)), "synthetic_profiles.csv")  # SYNTHETIC
  p <- swPressure(Z, LAT)
  tin <- function(eos) vapply(p, function(pp) uniroot(function(t) swTheta(35, t, pp, referencePressure = 0, longitude = -63.5, latitude = LAT, eos = eos) - 10, c(5, 15), tol = 1e-12)[["root"]], 0)
  wr(data.frame(depth = Z, pressure = p, temperature = 10, salinity = 35, temperature_theta10_unesco = tin("unesco"), temperature_theta10_gsw = tin("gsw")), "uniform_column.csv")  # SYNTHETIC
}
eos_cmp <- function() {
  d <- rd("ctd_input.csv"); ctd <- mkctd(d$salinity, d$temperature, d$pressure)
  u <- diag3(ctd, "unesco", TRUE); g <- diag3(ctd, "gsw", TRUE)
  wr(data.frame(pressure = d$pressure, theta_unesco = u$theta, theta_gsw = g$theta, sigmaTheta_unesco = u$sigmaTheta,
                sigmaTheta_gsw = g$sigmaTheta, N2_unesco = u$N2, N2_gsw = g$N2), "eos_comparison.csv")
  fin <- all(is.finite(c(u$theta, g$theta, u$sigmaTheta, g$sigmaTheta))) && all(is.finite(c(u$N2, g$N2)))
  wj(list(n = length(d$pressure), finite = fin, same_length = length(u$N2) == length(g$N2) && length(u$sigmaTheta) == length(g$sigmaTheta),
          max_abs_sigmaTheta_diff = max(abs(g$sigmaTheta - u$sigmaTheta)), pearson_sigmaTheta = cor(g$sigmaTheta, u$sigmaTheta),
          max_abs_N2_diff = max(abs(g$N2 - u$N2), na.rm = TRUE), max_abs_theta_diff = max(abs(g$theta - u$theta))), "eos_summary.json")
}
sweep <- function() {
  d <- rd("synthetic_profiles.csv"); rows <- list(); sm <- list()
  for (zml in ZML) {
    s <- d[d$zml == zml, ]; for (eos in c("unesco", "gsw")) {
      r <- diag3(mkctd(s$salinity, s$temperature, s$pressure), eos)
      i <- which.max(r$N2)
      rows[[length(rows) + 1]] <- data.frame(zml = zml, eos = eos, depth = s$depth, sigmaTheta = r$sigmaTheta, N2 = r$N2)
      sm[[paste0(eos, "_", zml)]] <- list(zml = zml, eos = eos, z_N2max = s$depth[i], N2max = r$N2[i])
    }
  }
  wr(do.call(rbind, rows), "stratification_sweep.csv")
  wj(sm, "stratification_summary.json")
}
null_col <- function() {
  d <- rd("uniform_column.csv"); res <- list(); rows <- list()
  for (eos in c("unesco", "gsw")) {
    r <- diag3(mkctd(d$salinity, d$temperature, d$pressure), eos)
    t2 <- d[[paste0("temperature_theta10_", eos)]]; r2 <- diag3(mkctd(d$salinity, t2, d$pressure), eos)
    rows[[eos]] <- data.frame(eos = eos, depth = d$depth, sigmaTheta = r$sigmaTheta, N2 = r$N2, sigmaTheta_uniformTheta = r2$sigmaTheta, N2_uniformTheta = r2$N2)
    res[[eos]] <- list(max_abs_N2 = max(abs(r$N2), na.rm = TRUE), std_sigmaTheta = sd(r$sigmaTheta),
                       suppl_uniformTheta_max_abs_N2 = max(abs(r2$N2), na.rm = TRUE), suppl_uniformTheta_std_sigmaTheta = sd(r2$sigmaTheta))
  }
  wr(do.call(rbind, rows), "uniform_null.csv"); wj(res, "uniform_null_summary.json")
}
aggregate <- function() {
  e <- rd("eos_comparison.csv"); sw <- rd("stratification_sweep.csv"); un <- rd("uniform_null.csv")
  pe <- max(abs(e$sigmaTheta_gsw - e$sigmaTheta_unesco)); r <- cor(e$sigmaTheta_gsw, e$sigmaTheta_unesco)
  fin <- all(is.finite(e$theta_gsw)) && all(is.finite(e$theta_unesco)) && all(is.finite(e$sigmaTheta_gsw)) && all(is.finite(e$sigmaTheta_unesco)) && all(is.finite(e$N2_gsw)) && all(is.finite(e$N2_unesco))
  c1 <- fin && pe < 0.05 && r > 0.9999
  crit2 <- list(); ok2 <- TRUE
  for (eos in c("unesco", "gsw")) {
    zs <- sapply(ZML, function(z) { s <- sw[sw$zml == z & sw$eos == eos, ]; s$depth[which.max(s$N2)] })
    ns <- sapply(ZML, function(z) { s <- sw[sw$zml == z & sw$eos == eos, ]; max(s$N2) })
    ok <- all(diff(zs) > 0) && all(abs(zs - ZML) <= 1.5) && all(ns > 1e-4); ok2 <- ok2 && ok
    crit2[[eos]] <- list(z_N2max = zs, N2max = ns, pass = ok)
  }
  c3 <- TRUE; crit3 <- list()
  for (eos in c("unesco", "gsw")) {
    u <- un[un$eos == eos, ]; m <- max(abs(u$N2)); s <- sd(u$sigmaTheta)
    ok <- m <= 1e-10 && s <= 1e-8; c3 <- c3 && ok; crit3[[eos]] <- list(max_abs_N2 = m, std_sigmaTheta = s, pass = ok, supplementary_uniform_potential_temperature = list(max_abs_N2 = max(abs(u$N2_uniformTheta)), std_sigmaTheta = sd(u$sigmaTheta_uniformTheta)))
  }
  wj(list(C1_eos_consistency = list(max_abs_sigmaTheta_diff = pe, pearson = r, finite = fin, pass = c1),
          C2_depth_tracking = c(crit2, list(pass = ok2)), C3_uniform_null = c(crit3, list(pass = c3)),
          all_science_pass = c1 && ok2 && c3), "validation_report.json")
}
render <- function() {
  e <- rd("eos_comparison.csv"); sw <- rd("stratification_sweep.csv"); un <- rd("uniform_null.csv"); sp <- rd("synthetic_profiles.csv"); ci <- rd("ctd_input.csv")
  dir.create(file.path(OUT, "figures"), showWarnings = FALSE)
  png(file.path(OUT, "ts_diagram_ctd.png"), 900, 700, res = 110, type = "cairo")
  plot(ci$salinity, ci$temperature, pch = 19, col = hcl.colors(nrow(ci), "viridis")[rank(ci$pressure)], xlab = "Practical salinity", ylab = "In-situ temperature (degC)", main = "T-S diagram, oce::ctd (Halifax Harbour)"); grid(); dev.off()
  png(file.path(OUT, "eos_residuals.png"), 900, 700, res = 110, type = "cairo")
  plot(e$sigmaTheta_gsw - e$sigmaTheta_unesco, e$pressure, ylim = rev(range(e$pressure)), type = "b", pch = 19, xlab = "sigma_theta(TEOS-10) - sigma_theta(UNESCO) (kg/m3)", ylab = "Pressure (dbar)", main = "EOS residual profile, oce::ctd"); abline(v = 0, lty = 2); grid(); dev.off()
  png(file.path(OUT, "buoyancy_frequency_sweep.png"), 900, 700, res = 110, type = "cairo")
  s <- sw[sw$eos == "gsw", ]; cols <- c("#1b9e77", "#d95f02", "#7570b3", "#e7298a")
  plot(NA, xlim = range(s$N2), ylim = c(100, 0), xlab = "N2 (1/s2)", ylab = "Depth (m)", main = "N2(z), synthetic tanh thermocline, TEOS-10")
  for (i in seq_along(ZML)) { t <- s[s$zml == ZML[i], ]; lines(t$N2, t$depth, col = cols[i], lwd = 2); abline(h = ZML[i], col = cols[i], lty = 3) }
  legend("bottomright", legend = paste("z_ML =", ZML, "m"), col = cols, lwd = 2); grid(); dev.off()
  png(file.path(OUT, "uniform_null_profiles.png"), 900, 700, res = 110, type = "cairo")
  g <- un[un$eos == "gsw", ]; plot(g$N2, g$depth, ylim = c(100, 0), type = "l", lwd = 2, xlab = "N2 (1/s2)", ylab = "Depth (m)", main = "Uniform-column null (synthetic), TEOS-10"); grid(); dev.off()
  files <- c(list.files(OUT, pattern = "\\.(csv|json|png)$"))
  old <- setwd(OUT); utils::tar("results-bundle.tar.gz", files = files, compression = "gzip", tar = "internal"); setwd(old)
}
a <- commandArgs(trailingOnly = TRUE)
switch(a[1], prepare = prepare(), eos = eos_cmp(), sweep = sweep(), nullctl = null_col(), aggregate = aggregate(), render = render())
