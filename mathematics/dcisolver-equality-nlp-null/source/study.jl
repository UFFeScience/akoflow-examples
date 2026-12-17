# DCISolver.jl checks on equality-constrained problems with known optima: baseline, tolerance and dimension sweep,
# and infeasible / unconstrained controls. Subcommands: generate, baseline, sweep, controls, aggregate.
# Outputs go to ./outputs; upstream outputs are read from ./inputs. Figures come from render.py.
using DCISolver, ADNLPModels, NLPModels, SolverCore, LinearAlgebra, Random, Printf

const OUT = "outputs"
mkpath(OUT)
const SEED = 42
const TOLS = [1e-3, 1e-5, 1e-7, 1e-9]
const DIMS = [10, 50, 100]

function locate(name)
    isfile(joinpath(OUT, name)) && return joinpath(OUT, name)
    if isdir("inputs")
        for (root, _d, files) in walkdir("inputs")
            name in files && return joinpath(root, name)
        end
    end
    error("Missing input " * name)
end

fmt(x::AbstractFloat) = isfinite(x) ? @sprintf("%.10g", x) : string(x)
fmt(x) = string(x)
function writecsv(name, header, rows)
    open(joinpath(OUT, name), "w") do io
        println(io, join(header, ","))
        for r in rows
            println(io, join(fmt.(r), ","))
        end
    end
end
readcsv(name) = (l = readlines(locate(name)); h = split(l[1], ","); [Dict(zip(h, split(x, ","))) for x in l[2:end]])
stage(s) = open(joinpath(OUT, "stage-$s.json"), "w") do io
    println(io, "{\"stage\": \"$s\", \"status\": \"ok\"}")
end

# ---------------------------------------------------------------- problems with exact optima (closed form)
function problem(name, n = 0)
    rng = MersenneTwister(SEED + n)
    if name == "hs6"           # (1-x1)^2 s.t. 10(x2-x1^2)=0
        return ADNLPModel(x -> (1 - x[1])^2, [-1.2, 1.0], x -> [10 * (x[2] - x[1]^2)], [0.0], [0.0]), [1.0, 1.0], 0.0
    elseif name == "hs7"       # log(1+x1^2)-x2 s.t. (1+x1^2)^2+x2^2=4
        return ADNLPModel(x -> log(1 + x[1]^2) - x[2], [2.0, 2.0], x -> [(1 + x[1]^2)^2 + x[2]^2 - 4], [0.0], [0.0]), [0.0, sqrt(3)], -sqrt(3)
    elseif name == "hs28"      # (x1+x2)^2+(x2+x3)^2 s.t. x1+2x2+3x3=1
        return ADNLPModel(x -> (x[1] + x[2])^2 + (x[2] + x[3])^2, [-4.0, 1.0, 1.0], x -> [x[1] + 2x[2] + 3x[3] - 1], [0.0], [0.0]), [0.5, -0.5, 0.5], 0.0
    elseif name == "hs48"      # (x1-1)^2+(x2-x3)^2+(x4-x5)^2 s.t. sum x = 5, x3-2(x4+x5) = -3
        return ADNLPModel(x -> (x[1] - 1)^2 + (x[2] - x[3])^2 + (x[4] - x[5])^2, [3.0, 5, -3, 2, -2],
                          x -> [sum(x) - 5, x[3] - 2 * (x[4] + x[5]) + 3], zeros(2), zeros(2)), ones(5), 0.0
    elseif name == "rosenbrock_circle"  # Rosenbrock on x1^2+x2^2=2, which passes through its minimum
        return ADNLPModel(x -> (1 - x[1])^2 + 100 * (x[2] - x[1]^2)^2, [-1.2, 1.0], x -> [x[1]^2 + x[2]^2 - 2], [0.0], [0.0]), [1.0, 1.0], 0.0
    elseif name == "quadratic_hyperplane"  # 1/2 x'Dx - b'x s.t. sum x = 1, D diagonal in [1, 10]
        d, b = 1 .+ 9 .* rand(rng, n), randn(rng, n)
        mu = (1 - sum(b ./ d)) / sum(1 ./ d)
        xs = (b .+ mu) ./ d
        return ADNLPModel(x -> 0.5 * sum(d .* x .^ 2) - dot(b, x), randn(rng, n), x -> [sum(x) - 1], [0.0], [0.0]), xs, 0.5 * sum(d .* xs .^ 2) - dot(b, xs)
    elseif name == "linear_sphere"  # c'x s.t. |x|^2 = 1
        c = randn(rng, n)
        return ADNLPModel(x -> dot(c, x), randn(rng, n), x -> [sum(x .^ 2) - 1], [0.0], [0.0]), -c ./ norm(c), -norm(c)
    elseif name == "infeasible_circles"  # x1^2+x2^2=1 and x1^2+x2^2=4 cannot both hold
        return ADNLPModel(x -> x[1]^2 + x[2]^2, [1.0, 0.5], x -> [x[1]^2 + x[2]^2 - 1, x[1]^2 + x[2]^2 - 4], zeros(2), zeros(2)), [NaN, NaN], NaN
    elseif name == "unconstrained_quadratic"  # 1/2 x'Ax - b'x, A SPD, no constraints
        M = randn(rng, n, n)
        A, b = M' * M + n * I, randn(rng, n)
        xs = A \ b
        return ADNLPModel(x -> 0.5 * dot(x, A * x) - dot(b, x), zeros(n)), xs, -0.5 * dot(b, xs)
    end
    error("unknown problem " * name)
end
const FIXED = ["hs6", "hs7", "hs28", "hs48", "rosenbrock_circle"]
const SCALABLE = ["quadratic_hyperplane", "linear_sphere"]

# Independent KKT residuals; the sign of the multipliers is checked against both conventions and the one DCI uses is kept.
function kkt(nlp, x, y)
    g = grad(nlp, x)
    nlp.meta.ncon == 0 && return 0.0, norm(g, Inf), norm(g, Inf)
    c, J = cons(nlp, x), jac(nlp, x)
    # The returned multipliers are reported as-is; the dual residual uses least-squares multipliers,
    # i.e. the norm of the gradient component outside the row space of J (independent of DCI's sign convention).
    yls = -(pinv(Matrix(J')) * g)
    return norm(c, Inf), norm(g + J' * yls, Inf), norm(y, Inf) == 0 ? -1.0 : min(norm(g + J' * y, Inf), norm(g - J' * y, Inf))
end

function solve(nlp, tol; x0 = nlp.meta.x0, ctol = tol, rtol = tol)
    NLPModels.reset!(nlp)
    local s
    t = @elapsed try
        s = dci(nlp, x0; atol = tol, rtol = rtol, ctol = ctol, max_time = 120.0, max_iter = 10000)
    catch e
        msg = replace(first(split(sprint(showerror, e), '\n')), "," => ";")
        c = nlp.meta.ncon > 0 ? norm(cons(nlp, x0), Inf) : 0.0
        return (status = Symbol("exception: " * msg), solution = fill(NaN, nlp.meta.nvar), objective = NaN, iter = -1, dual_feas = NaN, multipliers = Float64[]), c, NaN, NaN, 0.0, -1
    end
    p, d, dminus = kkt(nlp, s.solution, s.multipliers)
    return s, p, d, dminus, t, neval_obj(nlp) + neval_cons(nlp) + neval_grad(nlp) + neval_jac(nlp)
end

function warmup()
    nlp, _, _ = problem("hs28")
    dci(nlp; atol = 1e-6, rtol = 1e-6)
    nlp0, _, _ = problem("unconstrained_quadratic", 3)
    dci(nlp0; atol = 1e-6, rtol = 1e-6)
end

# ---------------------------------------------------------------- activities
function generate()
    rows = []
    for name in FIXED
        nlp, xs, fs = problem(name)
        push!(rows, (name, nlp.meta.nvar, nlp.meta.ncon, fs, join(fmt.(nlp.meta.x0[1:min(end, 5)]), " "), join(fmt.(xs[1:min(end, 5)]), " ")))
    end
    for name in SCALABLE, n in DIMS
        nlp, xs, fs = problem(name, n)
        push!(rows, ("$(name)_$n", n, 1, fs, "seeded", "closed form"))
    end
    for (name, n) in (("infeasible_circles", 0), ("unconstrained_quadratic", 10))
        nlp, xs, fs = problem(name, n)
        push!(rows, (name == "unconstrained_quadratic" ? "$(name)_10" : name, nlp.meta.nvar, nlp.meta.ncon, fs, name == "infeasible_circles" ? "1 0.5" : "0 (all)", name == "infeasible_circles" ? "none (infeasible)" : "A \\ b"))
    end
    writecsv("benchmarks.csv", ["problem", "variables", "constraints", "exact_objective", "start_point", "exact_solution"], rows)
    open(joinpath(OUT, "benchmarks.json"), "w") do io
        println(io, "{\"synthetic\": true, \"seed\": $SEED, \"tolerances\": [1e-3, 1e-5, 1e-7, 1e-9], \"dimensions\": [10, 50, 100], \"baseline\": {\"atol\": 1e-6, \"rtol\": 1e-6, \"ctol\": 1e-6}, \"note\": \"problems are rebuilt from closed-form definitions in study.jl; see benchmarks.csv\"}")
    end
    stage("generate")
end

function baseline()
    warmup()
    rows = []
    for name in vcat(FIXED, [(s, n) for s in SCALABLE for n in DIMS])
        label, (nlp, xs, fs) = name isa Tuple ? ("$(name[1])_$(name[2])", problem(name...)) : (name, problem(name))
        s, p, d, dm, t, ev = solve(nlp, 1e-6)
        # Default ctol (1e-5) for comparison: only atol and rtol set, as in the issue.
        s2, p2, d2, _, _, _ = solve(nlp, 1e-6; ctol = 1e-5)
        push!(rows, (label, nlp.meta.nvar, s.status, p, d, dm, s.dual_feas, abs(s.objective - fs), norm(s.solution - xs, Inf), s.iter, ev, t, s2.status, p2, abs(s2.objective - fs)))
    end
    writecsv("baseline_metrics.csv", ["problem", "variables", "status", "primal_residual", "dual_residual", "dual_residual_with_returned_multipliers", "dci_dual_feas", "objective_error", "solution_error",
                                      "iterations", "evaluations", "seconds", "status_default_ctol", "primal_residual_default_ctol", "objective_error_default_ctol"], rows)
    stage("baseline")
end

function sweep()
    warmup()
    rows = []
    for name in vcat(FIXED, [(s, n) for s in SCALABLE for n in DIMS])
        label, (nlp, xs, fs) = name isa Tuple ? ("$(name[1])_$(name[2])", problem(name...)) : (name, problem(name))
        for tol in TOLS
            s, p, d, dm, t, ev = solve(nlp, tol)
            reps = [solve(nlp, tol)[5] for _ in 1:4]
            push!(rows, (label, nlp.meta.nvar, tol, s.status, p, d, abs(s.objective - fs), norm(s.solution - xs, Inf), s.iter, ev, minimum(vcat(t, reps)), sort(vcat(t, reps))[3]))
        end
    end
    writecsv("sweep_metrics.csv", ["problem", "variables", "tolerance", "status", "primal_residual", "dual_residual", "objective_error", "solution_error", "iterations", "evaluations", "seconds_min", "seconds_median"], rows)
    stage("sweep")
end

function controls()
    warmup()
    rows = []
    for x0 in ([1.0, 0.5], [0.3, 0.2], [3.0, 1.0], [-2.0, 2.0], [0.0, 0.0])
        nlp, _, _ = problem("infeasible_circles")
        s, p, d, dm, t, ev = solve(nlp, 1e-6; x0 = x0)
        r2 = sum(s.solution .^ 2)
        push!(rows, ("infeasible_circles", "$(x0[1]) $(x0[2])", s.status, p, d, r2, NaN, s.iter, ev))
    end
    for n in (2, 10, 50, 100)
        nlp, xs, fs = problem("unconstrained_quadratic", n)
        s, p, d, dm, t, ev = solve(nlp, 1e-6)
        push!(rows, ("unconstrained_quadratic_$n", "zeros", s.status, 0.0, d, NaN, norm(s.solution - xs, Inf), s.iter, ev))
    end
    writecsv("control_metrics.csv", ["problem", "start_point", "status", "primal_residual", "dual_residual", "final_radius_squared", "solution_error", "iterations", "evaluations"], rows)
    stage("controls")
end

function aggregate()
    b, s, c = readcsv("baseline_metrics.csv"), readcsv("sweep_metrics.csv"), readcsv("control_metrics.csv")
    f(x) = parse(Float64, x)
    c1 = all(r -> r["status"] == "first_order" && f(r["primal_residual"]) <= 1e-6 && f(r["dual_residual"]) <= 1e-6 && f(r["objective_error"]) <= 1e-6, b)
    worst = (maximum(f(r["primal_residual"]) for r in b), maximum(f(r["dual_residual"]) for r in b), maximum(f(r["objective_error"]) for r in b))
    fails2 = String[]
    for p in unique(r["problem"] for r in s)
        g = sort([r for r in s if r["problem"] == p], by = r -> -f(r["tolerance"]))
        for k in ("primal_residual", "dual_residual")
            v = [f(r[k]) for r in g]
            within = all(f(r[k]) <= 10 * f(r["tolerance"]) for r in g)
            mono = all(v[i+1] <= v[i] for i in 1:length(v)-1)
            within && mono && v[end] < v[1] || push!(fails2, "$p:$k" * (within ? "" : ":above_10x") * (mono ? "" : ":not_monotonic") * (v[end] < v[1] ? "" : ":not_lower") * (maximum(v) <= 1e-12 ? ":all_at_roundoff" : ""))
        end
    end
    inf = [r for r in c if r["problem"] == "infeasible_circles"]
    primary = inf[1]
    c3 = primary["status"] != "first_order" && f(primary["primal_residual"]) >= 0.5
    unc = [r for r in c if startswith(r["problem"], "unconstrained") && r["problem"] == "unconstrained_quadratic_10"][1]
    c4 = unc["status"] == "first_order" && f(unc["solution_error"]) <= 1e-8
    open(joinpath(OUT, "summary_metrics.csv"), "w") do io
        println(io, "criterion,limit,observed,passed")
        println(io, "baseline_kkt_and_objective,first_order and all three <= 1e-6,worst primal $(fmt(worst[1])) / dual $(fmt(worst[2])) / objective $(fmt(worst[3])),$c1")
        println(io, "tolerance_sweep,residual <= 10 atol; non-increasing; lower at 1e-9,$(length(fails2)) failing problem-residual pairs,$(isempty(fails2))")
        println(io, "infeasible_control,not first_order and primal >= 0.5,$(primary["status"]) / $(primary["primal_residual"]),$c3")
        println(io, "unconstrained_control,first_order and solution error <= 1e-8,$(unc["status"]) / $(unc["solution_error"]),$c4")
        println(io, "one_vs_two_slots,<= 1e-10,not measured,not measured")
    end
    open(joinpath(OUT, "validation_report.json"), "w") do io
        println(io, "{\"issue\": 1353, \"synthetic\": true, \"criteria\": {\"baseline\": $c1, \"tolerance_sweep\": $(isempty(fails2)), \"infeasible_control\": $c3, \"unconstrained_control\": $c4}, \"tolerance_sweep_failures\": [" *
                    join(["\"$x\"" for x in fails2], ", ") * "], \"one_vs_two_slots\": \"not measured\", \"all_measured_criteria_met\": $(c1 && isempty(fails2) && c3 && c4)}")
    end
    stage("aggregate")
end

Dict("generate" => generate, "baseline" => baseline, "sweep" => sweep, "controls" => controls, "aggregate" => aggregate)[ARGS[1]]()
