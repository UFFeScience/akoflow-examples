suppressPackageStartupMessages({
  library(unmarked)
  library(jsonlite)
})

DATA_DIR <- "/app/data"
MODELS <- list(
  psi_habitat_p_temperature = c(det = "temp", state = "pond"),
  psi_constant_p_temperature = c(det = "temp", state = "1"),
  psi_habitat_p_constant = c(det = "1", state = "pond"),
  psi_constant_p_constant = c(det = "1", state = "1")
)
BOOTSTRAPS <- 200L

read_species <- function(species) {
  if (species == "american-toad") {
    prefix <- "AT"
    detection_file <- "AmToad.txt"
  } else if (species == "spring-peeper") {
    prefix <- "SP"
    detection_file <- "SpPeep.txt"
  } else {
    stop("Unknown species: ", species)
  }

  lines <- readLines(file.path(DATA_DIR, detection_file), warn = FALSE)
  n <- as.integer(sub("N=", "", lines[2], fixed = TRUE))
  t <- as.integer(sub("T=", "", lines[3], fixed = TRUE))
  history_lines <- lines[4:(3 + n)]
  if (length(history_lines) != n || any(nchar(history_lines) != t)) {
    stop("Detection history dimensions do not match the source header")
  }
  history <- do.call(rbind, lapply(history_lines, function(x) {
    strsplit(sub(" ", "", x, fixed = TRUE), "", fixed = TRUE)[[1]]
  }))
  y <- matrix(NA_real_, nrow = n, ncol = t)
  y[history == "1"] <- 1
  y[history == "0"] <- 0
  if (any(!history %in% c("0", "1", "-"))) stop("Unexpected detection code")

  pond_path <- file.path(DATA_DIR, paste0(prefix, "Ponds.txt"))
  pond_lines <- readLines(pond_path, warn = FALSE)[-1]
  pond <- as.numeric(pond_lines)
  temp <- as.matrix(read.table(file.path(DATA_DIR, paste0(prefix, "Temp.txt")),
                               header = FALSE, check.names = FALSE))
  if (nrow(temp) != n || ncol(temp) != t || length(pond) != n) {
    stop("Site or occasion covariates do not match detection histories")
  }

  observed <- !is.na(y)
  temp_mean <- mean(temp[observed])
  temp_sd <- sd(temp[observed])
  temp_z <- (temp - temp_mean) / temp_sd
  if (any(!is.finite(temp_z[observed]))) stop("Observed temperature is not finite")

  list(species = species, y = y, pond = pond, temp = temp_z,
       n = n, occasions = t, visits = rowSums(observed),
       detectedSites = sum(rowSums(y == 1, na.rm = TRUE) > 0),
       detections = sum(y == 1, na.rm = TRUE), tempMean = temp_mean,
       tempSd = temp_sd)
}

design_matrices <- function(dat, model) {
  state <- if (model[["state"]] == "pond") cbind(1, dat$pond) else matrix(1, dat$n, 1)
  colnames(state) <- if (ncol(state) == 2) c("(Intercept)", "pond") else "(Intercept)"
  det <- vector("list", dat$n)
  obs <- vector("list", dat$n)
  for (i in seq_len(dat$n)) {
    idx <- which(!is.na(dat$y[i, ]))
    obs[[i]] <- dat$y[i, idx]
    if (model[["det"]] == "temp") {
      det[[i]] <- cbind(1, dat$temp[i, idx])
    } else {
      det[[i]] <- matrix(1, length(idx), 1)
    }
  }
  list(state = state, det = det, obs = obs)
}

log_add <- function(a, b) {
  top <- max(a, b)
  top + log(exp(a - top) + exp(b - top))
}

negative_log_likelihood <- function(beta, design, row_index = seq_along(design$obs)) {
  ns <- ncol(design$state)
  state_beta <- beta[seq_len(ns)]
  det_beta <- beta[ns + seq_len(ncol(design$det[[1]]))]
  ll <- 0
  for (i in row_index) {
    y <- design$obs[[i]]
    eta_psi <- sum(design$state[i, ] * state_beta)
    log_psi <- -log1p(exp(-eta_psi))
    log_unoccupied <- -log1p(exp(eta_psi))
    eta_p <- drop(design$det[[i]] %*% det_beta)
    log_p <- -log1p(exp(-eta_p))
    log_no_p <- -log1p(exp(eta_p))
    occupied_loglik <- sum(ifelse(y == 1, log_p, log_no_p))
    if (any(y == 1)) {
      ll <- ll + log_psi + occupied_loglik
    } else {
      ll <- ll + log_add(log_unoccupied, log_psi + occupied_loglik)
    }
  }
  -ll
}

fit_independent <- function(design, initial = NULL, row_index = seq_along(design$obs), multistart = TRUE) {
  p <- ncol(design$state) + ncol(design$det[[1]])
  starts <- list(if (!is.null(initial) && length(initial) == p && all(is.finite(initial))) initial else rep(0, p))
  if (multistart) for (psi0 in c(-2, 1)) for (det0 in c(-1, 1)) {
    candidate <- rep(0, p)
    candidate[1] <- psi0
    candidate[ncol(design$state) + 1] <- det0
    starts[[length(starts) + 1]] <- candidate
  }
  fits <- lapply(starts, function(start) {
    tryCatch(optim(start, negative_log_likelihood, design = design,
                   row_index = row_index, method = "BFGS",
                   control = list(maxit = 2000, reltol = 1e-11)),
             error = function(e) NULL)
  })
  fits <- Filter(Negate(is.null), fits)
  if (!length(fits)) return(NULL)
  fits <- fits[order(vapply(fits, `[[`, numeric(1), "value"))]
  fits[[1]]
}

state_mean <- function(beta, state_design, row_index) {
  eta <- drop(state_design[row_index, , drop = FALSE] %*% beta[seq_len(ncol(state_design))])
  mean(plogis(eta))
}

fit_one <- function(dat, model_name, terms) {
  design <- design_matrices(dat, terms)
  formula <- as.formula(paste0("~", terms[["det"]], " ~ ", terms[["state"]]))
  umf <- unmarkedFrameOccu(y = dat$y,
                           siteCovs = data.frame(pond = dat$pond),
                           obsCovs = list(temp = dat$temp))
  package_fit <- occu(formula, data = umf, starts = rep(0, ncol(design$state) + ncol(design$det[[1]])),
                      method = "BFGS", control = list(maxit = 2000, reltol = 1e-11))
  coefficients <- coef(package_fit)
  state_coefficients <- coefficients[grepl("^psi\\(", names(coefficients))]
  det_coefficients <- coefficients[grepl("^p\\(", names(coefficients))]
  independent <- fit_independent(design, c(unname(state_coefficients), unname(det_coefficients)))
  if (is.null(independent) || independent$convergence != 0) {
    stop("Independent likelihood optimizer did not converge for ", dat$species, "/", model_name)
  }
  ll_package <- -as.numeric(package_fit@negLogLike)
  ll_independent <- -independent$value
  if (!is.finite(ll_package) || abs(ll_package - ll_independent) > 1e-5) {
    stop("Independent and unmarked likelihoods differ for ", dat$species, "/", model_name,
         ": ", ll_package, " vs ", ll_independent)
  }

  state_beta <- independent$par[seq_len(ncol(design$state))]
  point_psi <- state_mean(independent$par, design$state, seq_len(dat$n))
  package_prediction <- predict(package_fit, type = "state")$Predicted
  if (max(abs(point_psi - mean(package_prediction))) > 1e-6) {
    stop("Occupancy predictions disagree for ", dat$species, "/", model_name)
  }

  seed_text <- paste(dat$species, model_name, "20261207", sep = ":")
  seed <- sum(utf8ToInt(seed_text) * seq_along(utf8ToInt(seed_text))) %% .Machine$integer.max
  set.seed(seed)
  estimates <- rep(NA_real_, BOOTSTRAPS)
  for (b in seq_len(BOOTSTRAPS)) {
    sampled_sites <- sample.int(dat$n, dat$n, replace = TRUE)
    boot_fit <- fit_independent(design, independent$par, sampled_sites, multistart = FALSE)
    if (!is.null(boot_fit) && boot_fit$convergence == 0 && all(is.finite(boot_fit$par))) {
      estimates[b] <- state_mean(boot_fit$par, design$state, sampled_sites)
    }
  }
  valid_bootstraps <- sum(is.finite(estimates))
  if (valid_bootstraps < 0.98 * BOOTSTRAPS) {
    stop("Too many nonconverged bootstrap fits for ", dat$species, "/", model_name,
         ": ", valid_bootstraps, "/", BOOTSTRAPS)
  }
  se_psi <- sd(estimates, na.rm = TRUE)
  if (!is.finite(se_psi)) stop("Bootstrap uncertainty is not finite")

  list(model = model_name, formula = paste(deparse(formula), collapse = ""),
       parameters = as.list(setNames(as.numeric(independent$par),
                                    c(paste0("psi", seq_len(ncol(design$state))),
                                      paste0("p", seq_len(ncol(design$det[[1]])))))),
       logLikelihood = ll_package, independentLogLikelihood = ll_independent,
       likelihoodAbsoluteDifference = abs(ll_package - ll_independent),
       parameterCount = length(coefficients), AIC = -2 * ll_package + 2 * length(coefficients),
       psi = point_psi, bootstrapSE = se_psi,
       bootstrapReplicates = BOOTSTRAPS, successfulBootstraps = valid_bootstraps,
       checks = list(unmarkedConverged = is.finite(ll_package),
                     independentConverged = independent$convergence == 0,
                     likelihoodAgreement = abs(ll_package - ll_independent) <= 1e-5,
                     occupancyPredictionAgreement = max(abs(point_psi - mean(package_prediction))) <= 1e-6))
}

fit_species <- function(species, output) {
  dat <- read_species(species)
  expected_detected <- if (species == "american-toad") 10 else 24
  expected_visits <- if (species == "american-toad") 8.9 else 9.6
  if (dat$n != 29 || dat$detectedSites != expected_detected) {
    stop("Source data does not match the paper's site/detection count")
  }
  if (abs(mean(dat$visits) - expected_visits) > 0.1) {
    stop("Observed visits per site disagree with the published summary")
  }
  fits <- lapply(names(MODELS), function(name) fit_one(dat, name, MODELS[[name]]))
  names(fits) <- names(MODELS)
  aics <- vapply(fits, `[[`, numeric(1), "AIC")
  delta <- aics - min(aics)
  weights <- exp(-0.5 * delta) / sum(exp(-0.5 * delta))
  for (i in seq_along(fits)) {
    fits[[i]]$deltaAIC <- delta[i]
    fits[[i]]$AICWeight <- weights[i]
  }
  result <- list(species = species, nSites = dat$n, occasions = dat$occasions,
                 meanVisits = mean(dat$visits), minVisits = min(dat$visits),
                 maxVisits = max(dat$visits), detections = dat$detections,
                 detectedSites = dat$detectedSites,
                 naiveOccupancy = dat$detectedSites / dat$n,
                 temperatureMeanC = dat$tempMean, temperatureSampleSdC = dat$tempSd,
                 temperatureStandardization = "mean and sample SD over surveyed site-days only",
                 bootstrapMethod = "nonparametric site resampling; fixed seed; 200 replicates",
                 unmarkedVersion = as.character(packageVersion("unmarked")),
                 RVersion = as.character(getRversion()), models = fits,
                 passed = all(vapply(fits, function(x) all(unlist(x$checks)), logical(1))))
  dir.create(output, recursive = TRUE, showWarnings = FALSE)
  write_json(result, file.path(output, paste0(species, ".json")), auto_unbox = TRUE,
             pretty = TRUE, digits = 15, null = "null")
  if (!result$passed) stop("Scientific fit checks did not pass for ", species)
  cat(toJSON(list(species = species, nSites = dat$n, detectedSites = dat$detectedSites,
                  naiveOccupancy = dat$detectedSites / dat$n,
                  models = lapply(fits, function(x) x[c("model", "deltaAIC", "AICWeight", "psi", "bootstrapSE")])),
                 auto_unbox = TRUE, digits = 8), "\n")
}

aggregate_results <- function(output) {
  species <- c("american-toad", "spring-peeper")
  inputs <- lapply(species, function(s) fromJSON(file.path(".", paste0(s, ".json")), simplifyVector = FALSE))
  names(inputs) <- species
  rows <- list()
  for (s in species) for (model in inputs[[s]]$models) {
    rows[[length(rows) + 1]] <- data.frame(
      species = s, model = model$model, deltaAIC = as.numeric(model$deltaAIC),
      AICWeight = as.numeric(model$AICWeight), psi = as.numeric(model$psi),
      bootstrapSE = as.numeric(model$bootstrapSE),
      nSites = as.integer(inputs[[s]]$nSites), detectedSites = as.integer(inputs[[s]]$detectedSites))
  }
  table <- do.call(rbind, rows)
  dir.create(output, recursive = TRUE, showWarnings = FALSE)
  write.csv(table, file.path(output, "table1-results.csv"), row.names = FALSE)
  summary <- list(source = "MacKenzie et al. 2002, Table 1; Figshare v1 supplement",
                  passed = all(vapply(inputs, `[[`, logical(1), "passed")),
                  species = inputs, table = table)
  write_json(summary, file.path(output, "summary.json"), auto_unbox = TRUE,
             pretty = TRUE, digits = 15, null = "null")

  png(file.path(output, "occupancy-models.png"), width = 1500, height = 900, res = 150)
  oldpar <- par(mfrow = c(1, 2), mar = c(9, 4, 3, 1), oma = c(0, 0, 1, 0))
  for (s in species) {
    selected <- table[table$species == s, ]
    x <- seq_len(nrow(selected))
    yrange <- range(c(0, 1, selected$psi - selected$bootstrapSE, selected$psi + selected$bootstrapSE))
    plot(x, selected$psi, ylim = yrange, xaxt = "n", pch = 19, cex = 1.2,
         xlab = "", ylab = "Estimated occupancy (mean ψ)",
         main = if (s == "american-toad") "American toad (10/29 detected)" else "Spring peeper (24/29 detected)")
    axis(1, at = x, labels = gsub("_", "\n", selected$model), las = 2, cex.axis = 0.78)
    arrows(x, selected$psi - selected$bootstrapSE, x, selected$psi + selected$bootstrapSE,
           angle = 90, code = 3, length = 0.04)
    abline(h = if (s == "american-toad") 10/29 else 24/29, col = "#777777", lty = 2)
  }
  mtext("Dashed line: naïve detected-site fraction; bars: nonparametric site-bootstrap SE", side = 1, outer = TRUE, line = -1.5, cex = 0.9)
  par(oldpar)
  dev.off()
  if (!summary$passed) stop("Aggregate validation failed")
  cat(toJSON(list(passed = summary$passed, rows = nrow(table), outputs = c("summary.json", "table1-results.csv", "occupancy-models.png")), auto_unbox = TRUE), "\n")
}

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 2) stop("Usage: workflow.R fit <species> [output] | aggregate <output>")
stage <- args[[1]]
if (stage == "fit") {
  species <- args[[2]]
  output <- if (length(args) >= 3) args[[3]] else "/work"
  fit_species(species, output)
} else if (stage == "aggregate") {
  output <- args[[2]]
  aggregate_results(output)
} else {
  stop("Unknown stage: ", stage)
}
