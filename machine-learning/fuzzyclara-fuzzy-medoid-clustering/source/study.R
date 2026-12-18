# Subsampling-based fuzzy medoid clustering with fuzzyclara 1.0.1 (commit a643106, MIT)
# AkoFlow Community Explorer #1421; reproduction slice of Weigert, Bauer, Gauss & Nalmpatian, JOSS 2025.
# Real data: the `travel` dataset bundled in fuzzyclara (MIT). SYNTHETIC data: a 4-cluster Gaussian
# mixture and an isotropic uniform null (N = 2000, d = 4, seed 42), generated here.
suppressPackageStartupMessages({library(fuzzyclara); library(jsonlite); library(cluster); library(ggplot2)})
SEED <- 42L; OUT <- "outputs"; dir.create(OUT, showWarnings = FALSE)
args <- commandArgs(trailingOnly = TRUE); step <- args[1]
dump <- function(x, name) write_json(x, file.path(OUT, name), auto_unbox = TRUE, digits = NA, pretty = TRUE)
load <- function(name) fromJSON(file.path(OUT, name))
sha <- function(p) unname(tools::md5sum(p))  # replaced below by sha256 via openssl-free helper
sha256 <- function(p) system2("sha256sum", p, stdout = TRUE) |> strsplit(" ") |> (\(x) x[[1]][1])()
travel_df <- function() as.data.frame(readRDS(file.path(OUT, "travel.rds")))
entropy <- function(U) { U <- as.matrix(U); k <- ncol(U); h <- -rowSums(ifelse(U > 0, U * log(U), 0)); mean(h / log(k)) }
nmi <- function(a, b) {
  t <- table(a, b) / length(a); pa <- rowSums(t); pb <- colSums(t)
  mi <- sum(ifelse(t > 0, t * log(t / outer(pa, pb)), 0))
  ha <- -sum(pa[pa > 0] * log(pa[pa > 0])); hb <- -sum(pb[pb > 0] * log(pb[pb > 0]))
  if (ha == 0 || hb == 0) return(0); mi / sqrt(ha * hb)
}
ari <- function(a, b) {
  t <- table(a, b); n <- sum(t); c2 <- function(x) sum(choose(x, 2))
  s <- c2(t); sa <- c2(rowSums(t)); sb <- c2(colSums(t)); e <- sa * sb / choose(n, 2)
  (s - e) / ((sa + sb) / 2 - e)
}
memb_ok <- function(U) { U <- as.matrix(U); list(min = min(U), max = max(U),
  max_row_sum_dev = max(abs(rowSums(U) - 1)), non_finite = sum(!is.finite(U))) }
sil <- function(X, labels, n = 2000) {
  set.seed(SEED); idx <- if (nrow(X) > n) sort(sample(nrow(X), n)) else seq_len(nrow(X))
  Xs <- scale(X)[idx, , drop = FALSE]; l <- as.integer(factor(labels[idx]))
  if (length(unique(l)) < 2) return(NA_real_)
  mean(silhouette(l, dist(Xs))[, "sil_width"])
}
fc <- function(d, k, type, m = 1.5, samples = 20, size = 1000)
  fuzzyclara(d, clusters = k, metric = "euclidean", algorithm = "clara", samples = samples,
             sample_size = size, type = type, m = m, seed = SEED, verbose = 0)
crit <- function(r) if (r$type == "fuzzy") r$avg_weighted_dist else r$avg_min_dist
timed <- function(expr) { t <- proc.time()[["elapsed"]]; v <- force(expr); list(v = v, s = proc.time()[["elapsed"]] - t) }

if (step == "prepare-data") {
  data("travel", package = "fuzzyclara"); tr <- as.data.frame(travel)
  saveRDS(tr, file.path(OUT, "travel.rds")); write.csv(tr, file.path(OUT, "travel.csv"), row.names = FALSE)
  set.seed(SEED); n <- 2000; ctr <- rbind(c(0, 0, 0, 0), c(4, 4, 0, 0), c(0, 4, 4, 0), c(4, 0, 4, 4))
  lab <- rep(1:4, each = n / 4); X <- ctr[lab, ] + matrix(rnorm(n * 4), n, 4)
  syn <- data.frame(x1 = X[, 1], x2 = X[, 2], x3 = X[, 3], x4 = X[, 4], truth = lab)
  set.seed(SEED); nul <- data.frame(matrix(runif(n * 4), n, 4)); names(nul) <- paste0("x", 1:4)
  write.csv(syn, file.path(OUT, "synthetic_mixture.csv"), row.names = FALSE)
  write.csv(nul, file.path(OUT, "synthetic_null.csv"), row.names = FALSE)
  dump(list(travel_rows = nrow(tr), travel_cols = names(tr), synthetic_rows = n, null_rows = n,
            synthetic = "SYNTHETIC: 4 Gaussian clusters (unit sd, centres in R^4), uniform null on [0,1]^4, seed 42",
            sha256 = list(travel_csv = sha256(file.path(OUT, "travel.csv")),
                          synthetic_mixture_csv = sha256(file.path(OUT, "synthetic_mixture.csv")),
                          synthetic_null_csv = sha256(file.path(OUT, "synthetic_null.csv"))),
            fuzzyclara_version = as.character(packageVersion("fuzzyclara")), r_version = R.version.string),
       "prepare.json")
} else if (step == "travel-elbow") {
  tr <- travel_df(); rng <- 1:10; note <- "k = 1..10"
  ev <- tryCatch(timed(evaluate_cluster_numbers(tr, clusters_range = rng, samples = 20, sample_size = 1000,
                         type = "fuzzy", m = 1.5, seed = SEED, verbose = 0, plot = FALSE, return_results = TRUE)),
                 error = function(e) NULL)
  if (is.null(ev)) { rng <- 2:10; note <- "k = 1 failed in fuzzyclara, evaluated k = 2..10"
    ev <- timed(evaluate_cluster_numbers(tr, clusters_range = rng, samples = 20, sample_size = 1000,
                type = "fuzzy", m = 1.5, seed = SEED, verbose = 0, plot = FALSE, return_results = TRUE)) }
  res <- ev$v; cr <- sapply(res, crit)
  r5 <- res[[which(rng == 5)]]; U <- as.matrix(r5$membership_scores)
  saveRDS(r5, file.path(OUT, "travel_fuzzy_k5.rds"))
  write.csv(data.frame(k = rng, avg_weighted_dist = cr), file.path(OUT, "travel_elbow.csv"), row.names = FALSE)
  write.csv(cbind(tr[r5$medoids, , drop = FALSE], medoid_row = r5$medoids), file.path(OUT, "travel_k5_medoids.csv"), row.names = FALSE)
  dump(list(note = note, k = rng, criterion = cr, seconds = ev$s, k5 = list(medoids = r5$medoids,
            avg_weighted_dist = crit(r5), cluster_sizes = as.vector(table(r5$clustering)),
            silhouette_subsample2000 = sil(tr, r5$clustering), membership = memb_ok(U), entropy = entropy(U))),
       "travel_elbow.json")
} else if (step == "travel-fuzziness") {
  tr <- travel_df(); out <- list(); rows <- list()
  h <- timed(fc(tr, 5, "hard")); out$hard <- list(criterion = crit(h$v), seconds = h$s,
    sizes = as.vector(table(h$v$clustering)), silhouette_subsample2000 = sil(tr, h$v$clustering))
  for (m in c(1.25, 1.5, 2.0)) {
    r <- timed(fc(tr, 5, "fuzzy", m = m)); U <- as.matrix(r$v$membership_scores)
    core <- mean(apply(U, 1, max) >= 0.8)
    out[[paste0("m", m)]] <- list(m = m, criterion = crit(r$v), seconds = r$s, entropy = entropy(U), core_share_0.8 = core,
      membership = memb_ok(U), ari_vs_hard = ari(r$v$clustering, h$v$clustering))
    rows[[length(rows) + 1]] <- data.frame(m = m, entropy = entropy(U), core_share = core, criterion = crit(r$v), seconds = r$s)
  }
  write.csv(do.call(rbind, rows), file.path(OUT, "travel_fuzziness.csv"), row.names = FALSE)
  dump(out, "travel_fuzziness.json")
} else if (step == "synthetic-recovery") {
  syn <- read.csv(file.path(OUT, "synthetic_mixture.csv")); X <- syn[, 1:4]; out <- list()
  h <- timed(fc(X, 4, "hard", size = 500)); f <- timed(fc(X, 4, "fuzzy", size = 500)); U <- as.matrix(f$v$membership_scores)
  mx <- apply(U, 1, max)
  out$hard <- list(ari = ari(h$v$clustering, syn$truth), nmi = nmi(h$v$clustering, syn$truth), seconds = h$s)
  out$fuzzy <- list(ari = ari(f$v$clustering, syn$truth), nmi = nmi(f$v$clustering, syn$truth), seconds = f$s,
    entropy = entropy(U), membership = memb_ok(U), boundary_share_max_lt_0.6 = mean(mx < 0.6),
    silhouette = sil(X, f$v$clustering))
  write.csv(cbind(syn, fuzzy_cluster = f$v$clustering, hard_cluster = h$v$clustering, max_membership = mx),
            file.path(OUT, "synthetic_assignments.csv"), row.names = FALSE)
  dump(out, "synthetic_recovery.json")
} else if (step == "null-control-determinism") {
  nul <- read.csv(file.path(OUT, "synthetic_null.csv")); out <- list()
  f <- fc(nul, 4, "fuzzy", size = 500); U <- as.matrix(f$membership_scores)
  out$null <- list(silhouette = sil(nul, f$clustering), entropy = entropy(U), membership = memb_ok(U))
  write.csv(cbind(nul, fuzzy_cluster = f$clustering, max_membership = apply(U, 1, max)),
            file.path(OUT, "null_assignments.csv"), row.names = FALSE)
  tr <- travel_df(); a <- fc(tr, 5, "fuzzy"); b <- fc(tr, 5, "fuzzy")
  Ua <- as.matrix(a$membership_scores); Ub <- as.matrix(b$membership_scores)
  out$determinism <- list(same_medoids = identical(a$medoids, b$medoids), ari = ari(a$clustering, b$clustering),
    max_abs_membership_diff = max(abs(Ua - Ub)))
  dump(out, "null_determinism.json")
} else if (step == "aggregate-and-validate") {
  e <- load("travel_elbow.json"); fz <- load("travel_fuzziness.json"); s <- load("synthetic_recovery.json"); nd <- load("null_determinism.json")
  cr <- setNames(e$criterion, e$k); g <- function(k) if (as.character(k) %in% names(cr)) cr[[as.character(k)]] else NA
  mb <- list(e$k5$membership, fz$m1.25$membership, fz$m1.5$membership, fz$m2$membership, s$fuzzy$membership, nd$null$membership)
  c1v <- all(is.finite(e$criterion) & e$criterion > 0) && isTRUE(g(5) < g(2)) && (is.na(g(1)) || g(2) < g(1)) && isTRUE(g(10) <= g(5))
  crits <- data.frame(
    id = paste0("C", 1:6),
    criterion = c("travel elbow finite, positive, Cp(5)<Cp(2)<Cp(1), Cp(10)<=Cp(5)",
                  "fuzzy memberships in [0,1], |row sum-1|<=1e-9, no NaN/Inf",
                  "travel entropy H(1.25)<H(1.5)<H(2.0)",
                  "synthetic ARI>=0.80 and NMI>=0.78 (hard and fuzzy)",
                  "null silhouette<=0.25 and entropy(null)-entropy(synthetic)>=0.15",
                  "identical medoids and labels (ARI=1) on repeated travel run"),
    observed = c(sprintf("Cp(1)=%s Cp(2)=%.4f Cp(5)=%.4f Cp(10)=%.4f", format(g(1), digits = 5), g(2), g(5), g(10)),
                 sprintf("min=%.3g max=%.3g max_dev=%.2e non_finite=%d", min(sapply(mb, `[[`, "min")), max(sapply(mb, `[[`, "max")),
                         max(sapply(mb, `[[`, "max_row_sum_dev")), sum(sapply(mb, `[[`, "non_finite"))),
                 sprintf("H=%.4f, %.4f, %.4f", fz$m1.25$entropy, fz$m1.5$entropy, fz$m2$entropy),
                 sprintf("hard ARI=%.3f NMI=%.3f; fuzzy ARI=%.3f NMI=%.3f", s$hard$ari, s$hard$nmi, s$fuzzy$ari, s$fuzzy$nmi),
                 sprintf("null sil=%.3f; entropy null-synthetic=%.3f", nd$null$silhouette, nd$null$entropy - s$fuzzy$entropy),
                 sprintf("same medoids=%s ARI=%.3f max|dU|=%.2e", nd$determinism$same_medoids, nd$determinism$ari, nd$determinism$max_abs_membership_diff)),
    pass = c(c1v,
             all(sapply(mb, `[[`, "min") >= 0) && all(sapply(mb, `[[`, "max") <= 1) && all(sapply(mb, `[[`, "max_row_sum_dev") <= 1e-9) && sum(sapply(mb, `[[`, "non_finite")) == 0,
             fz$m1.25$entropy < fz$m1.5$entropy && fz$m1.5$entropy < fz$m2$entropy,
             min(s$hard$ari, s$fuzzy$ari) >= 0.80 && min(s$hard$nmi, s$fuzzy$nmi) >= 0.78,
             nd$null$silhouette <= 0.25 && nd$null$entropy - s$fuzzy$entropy >= 0.15,
             isTRUE(nd$determinism$same_medoids) && nd$determinism$ari == 1))
  write.csv(crits, file.path(OUT, "validation.csv"), row.names = FALSE)
  dump(list(criteria = crits, passed = sum(crits$pass), total = nrow(crits)), "validation_report.json")
} else if (step == "render-gallery") {
  tr <- travel_df(); r5 <- readRDS(file.path(OUT, "travel_fuzzy_k5.rds")); figs <- c()
  sv <- function(p, name, w = 7, h = 4.5) { ggsave(file.path(OUT, name), p, width = w, height = h, dpi = 150); figs <<- c(figs, name) }
  el <- read.csv(file.path(OUT, "travel_elbow.csv"))
  sv(ggplot(el, aes(k, avg_weighted_dist)) + geom_line(linewidth = 1) + geom_point(size = 2) +
       geom_vline(xintercept = 5, linetype = 2, colour = "firebrick") + scale_x_continuous(breaks = el$k) +
       labs(title = "travel (N = 10,716): fuzzy CLARA elbow (m = 1.5, 20 samples x 1,000)",
            x = "number of clusters k", y = "average weighted distance to medoids") + theme_bw(), "travel_elbow.png")
  # In fuzzyclara 1.0.1 clara_parallel needs a `cluster` column in `data`, always maps `memb_score`
  # (so plot_membership_scores = TRUE) and does not subsample the scores, so all rows are drawn.
  set.seed(SEED); trc <- cbind(as.data.frame(scale(tr)), cluster = r5$clustering); rownames(trc) <- rownames(tr)
  sv(clara_parallel(r5, trc, plot_membership_scores = TRUE, sample_percentage = 1) +
       labs(title = "travel: 5-cluster fuzzy CLARA, standardised variables, medoids in grey, opacity = max membership (clara_parallel)"), "travel_parallel_medoids.png", 9, 5)
  fzr <- read.csv(file.path(OUT, "travel_fuzziness.csv"))
  sv(ggplot(fzr, aes(m, entropy)) + geom_line() + geom_point(size = 2) + geom_text(aes(label = sprintf("core %.0f%%", 100 * core_share)), vjust = -1, size = 3) +
       labs(title = "travel k = 5: membership entropy vs fuzziness exponent m", y = "mean normalised membership entropy") + theme_bw(), "travel_entropy_vs_m.png")
  sa <- read.csv(file.path(OUT, "synthetic_assignments.csv")); na <- read.csv(file.path(OUT, "null_assignments.csv"))
  dd <- rbind(data.frame(x = sa$x1, y = sa$x2, cl = factor(sa$fuzzy_cluster), u = sa$max_membership, set = "SYNTHETIC 4-cluster mixture"),
              data.frame(x = na$x1, y = na$x2, cl = factor(na$fuzzy_cluster), u = na$max_membership, set = "SYNTHETIC uniform null"))
  sv(ggplot(dd, aes(x, y, colour = cl, alpha = u)) + geom_point(size = 0.7) + facet_wrap(~set, scales = "free") +
       labs(title = "Fuzzy CLARA (k = 4, m = 1.5): colour = cluster, opacity = max membership", x = "x1", y = "x2") + theme_bw(), "synthetic_vs_null.png", 10, 4.5)
  ff <- list.files(OUT, full.names = TRUE); ff <- ff[!grepl("\\.rds$|results-bundle", ff)]
  dir.create("results", showWarnings = FALSE); file.copy(ff, "results", overwrite = TRUE)
  tar(file.path(OUT, "results-bundle.tar.gz"), "results", compression = "gzip", tar = "internal")
  dump(list(figures = figs, bundle_sha256 = sha256(file.path(OUT, "results-bundle.tar.gz"))), "gallery_meta.json")
} else stop("unknown step ", step)
cat(step, "done\n")
