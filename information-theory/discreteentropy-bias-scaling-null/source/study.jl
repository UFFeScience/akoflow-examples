# DiscreteEntropy.jl checks: undersampled bias sweep, uniform-alphabet scaling and a degenerate point-mass null.
# Subcommands: generate, undersampled, uniform, degenerate, validate. Outputs go to ./outputs; dependency outputs are
# read from ./inputs (or ./outputs when produced by the same activity). Figures and the final archive come from render.py.
using DiscreteEntropy, Random, Statistics, Printf, DelimitedFiles, SHA

const OUT = "outputs"
mkpath(OUT)
const SEED = 42
const K_ZIPF = 100
const S_ZIPF = 1.1
const RATIOS = [0.5, 1.0, 2.0, 5.0, 20.0]
const REPS = 20
const KS = [4, 16, 64, 256]
const ESTIMATORS = [("MLE", MaximumLikelihood), ("MillerMadow", MillerMadow), ("ChaoShen", ChaoShen), ("Grassberger", Grassberger),
                    ("Zhang", Zhang), ("Jeffrey", Jeffrey), ("NSB", NSB)]

function locate(name)
    isfile(joinpath(OUT, name)) && return joinpath(OUT, name)
    if isdir("inputs")
        for (root, _d, files) in walkdir("inputs")
            name in files && return joinpath(root, name)
        end
    end
    error("Missing input " * name)
end

function writecsv(name, header, rows)
    open(joinpath(OUT, name), "w") do io
        println(io, join(header, ","))
        for r in rows
            println(io, join(r, ","))
        end
    end
end

readcsv(name) = begin
    lines = readlines(locate(name))
    hdr = split(lines[1], ",")
    [Dict(hdr[i] => split(l, ",")[i] for i in eachindex(hdr)) for l in lines[2:end] if !isempty(l)]
end

function zipf_probs()
    p = [1 / i^S_ZIPF for i in 1:K_ZIPF]
    p ./ sum(p)
end

h_bits(p) = -sum(x -> x > 0 ? x * log2(x) : 0.0, p)

function sample_counts(rng, p, n)
    cum = cumsum(p)
    c = zeros(Int, length(p))
    for _ in 1:n
        c[min(searchsortedfirst(cum, rand(rng)), length(p))] += 1
    end
    c
end

encode(c) = join(c, ";")
decode(s) = parse.(Int, split(s, ";"))

function estimate(est, counts)
    t = @elapsed h = estimate_h(from_counts(counts), est)
    (h / log(2), t)   # bits
end

function generate()
    rng = MersenneTwister(SEED)
    p = zipf_probs()
    rows = []
    for r in RATIOS, rep in 1:REPS
        n = round(Int, r * K_ZIPF)
        push!(rows, [r, rep, n, encode(sample_counts(rng, p, n))])
    end
    writecsv("zipf_undersampled_counts.csv", ["ratio", "rep", "n", "counts"], rows)
    urows = []
    for k in KS
        push!(urows, [k, 20 * k, encode(sample_counts(rng, fill(1 / k, k), 20 * k))])
    end
    writecsv("uniform_scaling_counts.csv", ["k", "n", "counts"], urows)
    writecsv("degenerate_null_counts.csv", ["case", "n", "counts"], [["single_bin", 1000, "1000"], ["padded_50_bins", 1000, encode(vcat([1000], zeros(Int, 49)))]])
    open(joinpath(OUT, "generator.json"), "w") do io
        @printf(io, "{\n  \"seed\": %d,\n  \"rng\": \"MersenneTwister\",\n  \"zipf_k\": %d,\n  \"zipf_s\": %.1f,\n  \"zipf_true_entropy_bits\": %.12f,\n  \"ratios\": \"%s\",\n  \"replicates\": %d,\n  \"julia\": \"%s\",\n  \"discrete_entropy\": \"%s\",\n  \"counts_sha256\": \"%s\"\n}\n",
                SEED, K_ZIPF, S_ZIPF, h_bits(p), join(RATIOS, " "), REPS, VERSION, pkgversion(DiscreteEntropy),
                bytes2hex(sha256(read(joinpath(OUT, "zipf_undersampled_counts.csv")))))
    end
end

function undersampled()
    htrue = h_bits(zipf_probs())
    rows = []
    for row in readcsv("zipf_undersampled_counts.csv")
        counts = decode(row["counts"])
        for (name, est) in ESTIMATORS
            try
                h, t = estimate(est, counts)
                push!(rows, [row["ratio"], row["rep"], name, repr(h), @sprintf("%.3f", t), "ok"])
            catch e
                push!(rows, [row["ratio"], row["rep"], name, "NaN", "0", "error: " * first(split(sprint(showerror, e), '\n'))])
            end
        end
    end
    writecsv("undersampled-raw.csv", ["ratio", "rep", "estimator", "h_bits", "seconds", "status"], rows)
    summ = []
    for r in RATIOS, (name, _) in ESTIMATORS
        sel = [x for x in rows if parse(Float64, x[1]) == r && x[3] == name && x[6] == "ok"]
        hs = [parse(Float64, x[4]) for x in sel]
        isempty(hs) && continue
        push!(summ, [r, name, length(hs), @sprintf("%.6f", mean(hs)), @sprintf("%.6f", abs(mean(hs) - htrue)), @sprintf("%.6f", sqrt(mean((hs .- htrue) .^ 2))),
                     @sprintf("%.4f", 100 * abs(mean(hs) - htrue) / htrue), @sprintf("%.6f", htrue)])
    end
    writecsv("undersampled-summary.csv", ["n_over_k", "estimator", "n_ok", "mean_h_bits", "abs_bias_bits", "rmse_bits", "rel_error_percent", "true_h_bits"], summ)
end

function uniform()
    rows = []
    for row in readcsv("uniform_scaling_counts.csv")
        k = parse(Int, row["k"])
        counts = decode(row["counts"])
        for (name, est) in ESTIMATORS
            try
                h, t = estimate(est, counts)
                push!(rows, [k, name, repr(h), @sprintf("%.6f", log2(k)), @sprintf("%.4f", 100 * abs(h - log2(k)) / log2(k)), @sprintf("%.3f", t), "ok"])
            catch e
                push!(rows, [k, name, "NaN", @sprintf("%.6f", log2(k)), "NaN", "0", "error: " * first(split(sprint(showerror, e), '\n'))])
            end
        end
    end
    writecsv("uniform-scaling.csv", ["k", "estimator", "h_bits", "log2_k", "rel_error_percent", "seconds", "status"], rows)
end

function degenerate()
    rows = []
    for row in readcsv("degenerate_null_counts.csv")
        counts = decode(row["counts"])
        for (name, est) in ESTIMATORS
            try
                h, _ = estimate(est, counts)
                push!(rows, [row["case"], name, repr(h), "ok"])
            catch e
                push!(rows, [row["case"], name, "NaN", "error: " * first(split(sprint(showerror, e), '\n'))])
            end
        end
    end
    writecsv("degenerate-null.csv", ["case", "estimator", "h_bits", "status"], rows)
end

jstr(s) = "\"" * replace(replace(string(s), "\\" => "\\\\"), "\"" => "\\\"") * "\""

function validate()
    summ = readcsv("undersampled-summary.csv")
    uni = readcsv("uniform-scaling.csv")
    deg = readcsv("degenerate-null.csv")
    checks = []
    add(id, text, ok, detail) = push!(checks, (id, text, ok, detail))
    est_names = [n for (n, _) in ESTIMATORS]
    corrected = [n for n in est_names if n != "MLE"]
    bias(r, n) = begin
        x = [s for s in summ if parse(Float64, s["n_over_k"]) == r && s["estimator"] == n]
        isempty(x) ? NaN : parse(Float64, x[1]["abs_bias_bits"])
    end
    low_ok = Bool[]
    parts = String[]
    for r in (0.5, 1.0, 2.0)
        mle = bias(r, "MLE")
        better = [n for n in corrected if bias(r, n) < mle]
        push!(low_ok, !isempty(better))
        push!(parts, @sprintf("N/K=%.1f: MLE bias %.3f bits, %d of %d corrected estimators lower (best %s %.3f)", r, mle, length(better), length(corrected),
                              isempty(better) ? "none" : better[argmin([bias(r, n) for n in better])], isempty(better) ? NaN : minimum([bias(r, n) for n in better])))
    end
    rel20 = Dict(n => (x = [s for s in summ if parse(Float64, s["n_over_k"]) == 20.0 && s["estimator"] == n]; isempty(x) ? NaN : parse(Float64, x[1]["rel_error_percent"])) for n in est_names)
    conv_ok = all(v -> isfinite(v) && v <= 2.5, values(rel20))
    add("C1", "N/K in {0.5, 1, 2}: at least one corrected estimator has lower absolute bias than the MLE; N/K = 20: all estimators within 2.5% relative error",
        all(low_ok) && conv_ok, join(parts, "; ") * "; N/K=20 relative errors (%): " * join(["$n $(round(rel20[n], digits=2))" for n in est_names], ", "))
    uni_bad = String[]
    mono_bad = String[]
    for n in est_names
        rows = sort([u for u in uni if u["estimator"] == n && u["status"] == "ok"], by = u -> parse(Int, u["k"]))
        errs = [parse(Float64, u["rel_error_percent"]) for u in rows]
        hs = [parse(Float64, u["h_bits"]) for u in rows]
        (length(rows) != length(KS) || any(e -> !(e <= 1.5), errs)) && push!(uni_bad, @sprintf("%s (max error %.2f%%)", n, isempty(errs) ? NaN : maximum(errs)))
        (length(hs) != length(KS) || !all(diff(hs) .> 0)) && push!(mono_bad, n)
    end
    add("C2", "uniform alphabets K = 4, 16, 64, 256 at N = 20K: every estimator within 1.5% of log2 K and strictly increasing with K",
        isempty(uni_bad) && isempty(mono_bad), isempty(uni_bad) && isempty(mono_bad) ? "all estimators within 1.5% and monotone" :
        "estimators outside 1.5% at some K: " * join(uni_bad, ", ") * "; not monotone: " * join(mono_bad, ", "))
    mle_vals = [parse(Float64, d["h_bits"]) for d in deg if d["estimator"] == "MLE" && d["status"] == "ok"]
    bad = [@sprintf("%s/%s=%s", d["case"], d["estimator"], d["status"] == "ok" ? d["h_bits"] : d["status"]) for d in deg
           if !(d["status"] == "ok" && isfinite(parse(Float64, d["h_bits"])) && parse(Float64, d["h_bits"]) >= 0)]
    add("C3", "degenerate point mass: MLE at most 1e-12 bits and every estimator finite and non-negative",
        !isempty(mle_vals) && all(v -> v <= 1e-12, mle_vals) && isempty(bad),
        "MLE " * join(mle_vals, ", ") * " bits; estimators that failed finite/non-negative: " * (isempty(bad) ? "none" : join(bad, "; ")))
    files = ["zipf_undersampled_counts.csv", "uniform_scaling_counts.csv", "degenerate_null_counts.csv", "generator.json", "undersampled-raw.csv",
             "undersampled-summary.csv", "uniform-scaling.csv", "degenerate-null.csv"]
    add("C4", "all result tables are non-empty", all(f -> filesize(locate(f)) > 0, files), "$(length(files)) files")
    open(joinpath(OUT, "validation-report.json"), "w") do io
        println(io, "{\n  \"checks\": [")
        for (i, (id, text, ok, detail)) in enumerate(checks)
            println(io, "    {\"id\": ", jstr(id), ", \"criterion\": ", jstr(text), ", \"passed\": ", ok, ", \"observed\": ", jstr(detail), "}", i < length(checks) ? "," : "")
        end
        println(io, "  ],\n  \"all_passed\": ", all(c -> c[3], checks), "\n}")
    end
    println(join(["$(c[1])=$(c[3])" for c in checks], " "))
end

cmd = ARGS[1]
cmd == "generate" ? generate() : cmd == "undersampled" ? undersampled() : cmd == "uniform" ? uniform() :
cmd == "degenerate" ? degenerate() : cmd == "validate" ? validate() : error("unknown " * cmd)
