library(fastcpd)
library(jsonlite)
mode <- commandArgs(trailingOnly = TRUE)[1]
dir.create("outputs", showWarnings = FALSE)
out <- function(x) file.path("outputs", x)
input <- function(x) {
  if (file.exists(out(x))) return(out(x))
  files <- list.files("inputs", recursive = TRUE, full.names = TRUE)
  files <- files[basename(files) == x]
  stopifnot(length(files) == 1L)
  files
}
cp <- function(x) as.integer(x@cp_set)
mean_cp <- function(x, beta = "MBIC", adj = "MBIC") {
  cp(fastcpd_mean(x, beta = beta, cost_adjustment = adj))
}
fit <- function(name, f) {
  t <- system.time(breaks <- f())[["elapsed"]]
  data.frame(model = name, count = length(breaks), seconds = t,
             breakpoints = paste(breaks, collapse = ";"))
}
draw <- function(file, expr) {
  png(out(file), width = 1300, height = 870, res = 140, type = "cairo")
  on.exit(dev.off())
  force(expr)
}
if (mode == "prepare") {
  set.seed(42)
  noise <- rnorm(1000)
  set.seed(42)
  series <- list(well = as.numeric(well_log),
    temperature = occupancy$Temperature,
    drivers = as.numeric(uk_seatbelts[, "drivers"]),
    synthetic = rep(c(0, 3, -2), times = c(250, 350, 400)) + rnorm(1000),
    null = noise)
  stopifnot(all(vapply(series, function(x) all(is.finite(x)), logical(1))))
  saveRDS(series, out("series.rds"))
  write_json(lapply(series, length), out("inputs-summary.json"), auto_unbox = TRUE, pretty = TRUE)
} else if (mode %in% c("baseline", "sweep", "null", "render")) {
  s <- readRDS(input("series.rds"))
  if (mode == "baseline") {
    set.seed(1150)
    well_lm <- function(v) cp(fastcpd(y ~ constant - 1, data.frame(y = s$well, constant = 1), family = "lm",
                                       vanilla_percentage = v))
    drivers_ar <- function(v) cp(fastcpd_ar(diff(s$drivers, 12), order = 1L,
                                         beta = "BIC", cost_adjustment = "BIC",
                                         vanilla_percentage = v))
    rows <- rbind(fit("well PELT", function() well_lm(1)),
                  fit("well SeGD", function() well_lm(0)),
                  fit("well mean", function() mean_cp(s$well)),
                  fit("UK drivers AR(1) PELT", function() drivers_ar(1)),
                  fit("UK drivers AR(1) SeGD", function() drivers_ar(0)))
    write.csv(rows, out("baseline.csv"), row.names = FALSE)
  } else if (mode == "sweep") {
    one_series <- function(name, x) {
      named <- lapply(c("BIC", "MBIC", "MDL"), function(k)
        fit(k, function() mean_cp(x, k, k)))
      scaled <- lapply(c(.5, 1, 2), function(k)
        fit(paste0(k, "x log(n)"), function() mean_cp(x, k * log(length(x)), "BIC")))
      cbind(series = name, do.call(rbind, c(named, scaled)))
    }
    write.csv(rbind(one_series("well", s$well), one_series("temperature", s$temperature)),
              out("sweep.csv"), row.names = FALSE)
  } else if (mode == "null") {
    write_json(list(expected = c(250L, 600L),
                    detected = mean_cp(s$synthetic),
                    noise = mean_cp(s$null)),
               out("controls.json"), pretty = TRUE)
  } else {
    b <- read.csv(input("baseline.csv"))
    sweep <- read.csv(input("sweep.csv"))
    controls <- read_json(input("controls.json"), simplifyVector = TRUE)
    parse <- function(field) if (is.na(field) || !nzchar(field)) integer() else
      as.integer(strsplit(field, ";", fixed = TRUE)[[1]])
    draw("input.png", {
      par(mfrow = c(3, 1), mar = c(3, 4, 2, 1))
      plot(s$well, type = "l", col = "#264653", xlab = "", ylab = "Measurement", main = "Well-log measurements")
      plot(s$temperature, type = "l", col = "#2a9d8f", xlab = "", ylab = "Degrees C", main = "Room temperature")
      plot.ts(ts(s$drivers, start = c(1969, 1), frequency = 12), col = "#9c4f13",
              xlab = "Year", ylab = "Drivers", main = "UK drivers killed or seriously injured")
    })
    draw("detections.png", {
      par(mfrow = c(2, 1), mar = c(4, 4, 2, 1))
      for (i in 1:2) {
        plot(s$well, type = "l", col = "#264653", xlab = "Sample", ylab = "Measurement", main = b$model[i])
        abline(v = parse(b$breakpoints[i]), col = "#b83d24", lty = 2)
      }
    })
    draw("sensitivity.png", {
      par(mfrow = c(3, 1), mar = c(3, 4, 2, 1))
      for (dataset in c("well", "temperature")) {
        rows <- sweep[sweep$series == dataset, ]
        barplot(rows$count, names.arg = rows$model, col = rep(c("#2a9d8f", "#457b9d"), each = 3),
                ylab = "Detected changes", main = paste(dataset, "penalty sensitivity"))
      }
      plot(s$synthetic, type = "l", col = "#264653", xlab = "Sample", ylab = "Simulated value",
           main = sprintf("Synthetic regimes and noise control (%d noise breaks)", length(controls$noise)))
      abline(v = controls$expected, col = "#2a9d8f", lwd = 3)
      if (length(controls$detected)) abline(v = unlist(controls$detected), col = "#b83d24", lty = 2)
      legend("bottomleft", c("Expected", "Detected"), col = c("#2a9d8f", "#b83d24"),
             lty = c(1, 2), bty = "n")
    })
  }
} else if (mode == "report") {
  b <- read.csv(input("baseline.csv"))
  x <- read_json(input("controls.json"), simplifyVector = TRUE)
  rows <- read.csv(input("sweep.csv"))
  counts <- rows$count[rows$series == "well" & endsWith(rows$model, "x log(n)")]
  detected <- unlist(x$detected)
  h <- if (length(detected)) {
    d <- abs(outer(detected, x$expected, "-"))
    max(apply(d, 1, min), apply(d, 2, min))
  } else NA_real_
  check <- list(well_log_has_breaks = all(b$count[1:3] > 0L),
     well_numeric_penalty_monotonic = length(counts) == 3L && all(diff(counts) <= 0L),
     synthetic_recovery = length(detected) == length(x$expected) && h <= 5,
     noise_control = length(x$noise) == 0L)
  write_json(list(checks = check, passed = sum(unlist(check)), total = length(check),
                  hausdorff_samples = h, version = as.character(packageVersion("fastcpd"))),
             out("validation.json"), auto_unbox = TRUE, pretty = TRUE)
} else stop(paste("Unknown activity", mode))
