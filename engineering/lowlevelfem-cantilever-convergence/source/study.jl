# LowLevelFEM.jl 2D cantilever study: mesh convergence, load linearity, zero-load null.
using LowLevelFEM, LinearAlgebra, Printf

const OUT = "outputs"
mkpath(OUT)
const E = 2.0e5
const NU = 0.3
const LX = 10.0
const LY = 1.0
const LEVELS = [(10, 1), (20, 2), (40, 4), (80, 8)]
const REF = (40, 4)
const FACTORS = [0.5, 1.0, 2.0, 4.0]

function locate(name)
    p = joinpath(OUT, name)
    isfile(p) && return p
    for (root, _, files) in walkdir("inputs")
        name in files && return joinpath(root, name)
    end
    error("Missing input " * name)
end

function write_csv(name, header, rows)
    open(joinpath(OUT, name), "w") do io
        println(io, join(header, ","))
        for r in rows
            println(io, join(r, ","))
        end
    end
end

fmt(x) = @sprintf("%.17g", x)

function solve_case(nx, ny, fy)
    t0 = time()
    structured_rect_mesh(lx=LX, ly=LY, nx=nx, ny=ny, order=1)
    mat = Material("body", E=E, ν=NU)
    prob = Problem([mat], type=:PlaneStrain)
    bc = displacementConstraint("left", ux=0, uy=0)
    ld = load("right", fy=fy)
    K = stiffnessMatrix(prob)
    f = loadVector(prob, [ld])
    t1 = time()
    u = solveDisplacement(K, f, support=[bc])
    S = solveStress(u)
    t2 = time()
    uv = vec(u.a)
    U = 0.5 * dot(uv, K.A * uv)
    W = 0.5 * dot(vec(f.a), uv)
    tip = probe(u, LX, LY / 2, 0)
    return (dofs=length(uv), tip_uy=tip[2], normu=norm(uv), U=U, W=W, maxu=maximum(abs, uv),
            maxS=maximum(maximum(abs, x) for x in S.A), assemble_s=t1 - t0, solve_s=t2 - t1)
end

function prepare()
    write_csv("specs-mesh.csv", ["level", "nx", "ny", "lx", "ly", "fy"],
        [[i, nx, ny, LX, LY, -1.0] for (i, (nx, ny)) in enumerate(LEVELS)])
    write_csv("specs-linearity.csv", ["factor", "fy", "nx", "ny"],
        [[c, -c, REF[1], REF[2]] for c in FACTORS])
    write_csv("specs-material.csv", ["E", "nu", "problem_type", "lx", "ly", "units"],
        [[E, NU, "PlaneStrain", LX, LY, "consistent (E in MPa-like units, lengths unitless)"]])
    write_csv("specs-null.csv", ["fy", "nx", "ny"], [[0.0, REF[1], REF[2]]])
    println("specs written")
end

function mesh()
    rows = []
    for (i, (nx, ny)) in enumerate(LEVELS)
        r = solve_case(nx, ny, -1.0)
        resid = abs(r.U - r.W) / max(abs(r.U), 1e-15)
        push!(rows, [i, nx, ny, r.dofs, fmt(abs(r.tip_uy)), fmt(r.U), fmt(r.W), fmt(resid),
            fmt(r.maxS), fmt(r.assemble_s), fmt(r.solve_s)])
        println("mesh level $i done")
    end
    write_csv("mesh-convergence.csv", ["level", "nx", "ny", "dofs", "tip_abs_uy", "strain_energy_U",
        "half_f_dot_u", "energy_work_rel_residual", "max_abs_stress", "assemble_s", "solve_s"], rows)
end

function linearity()
    base = solve_case(REF[1], REF[2], -1.0)
    rows = []
    for c in FACTORS
        r = solve_case(REF[1], REF[2], -c)
        ru = r.normu / (c * base.normu) - 1
        rU = r.U / (c^2 * base.U) - 1
        push!(rows, [c, -c, fmt(abs(r.tip_uy)), fmt(r.normu), fmt(r.U), fmt(ru), fmt(rU)])
    end
    write_csv("load-linearity.csv", ["factor", "fy", "tip_abs_uy", "norm_u", "strain_energy_U",
        "disp_ratio_minus_1", "energy_ratio_minus_1"], rows)
end

function nullcase()
    r = solve_case(REF[1], REF[2], 0.0)
    write_csv("zero-load-null.csv", ["fy", "nx", "ny", "dofs", "max_abs_u", "max_abs_stress", "abs_U"],
        [[0.0, REF[1], REF[2], r.dofs, fmt(r.maxu), fmt(r.maxS), fmt(abs(r.U))]])
end

mode = ARGS[1]
Dict("prepare" => prepare, "mesh" => mesh, "linearity" => linearity, "null" => nullcase)[mode]()
