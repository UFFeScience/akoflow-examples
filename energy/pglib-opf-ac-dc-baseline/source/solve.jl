# One OPF solve (case x formulation) with PowerModels.jl; writes outputs/solution-<case>-<form>.json
t_load = @elapsed begin
    using PowerModels, Ipopt, JSON, Pkg
end
PowerModels.silence()
case, form = ARGS[1], ARGS[2]
solver = optimizer_with_attributes(Ipopt.Optimizer, "print_level" => 0, "tol" => 1e-8, "max_iter" => 3000)
t_parse = @elapsed data = parse_file("/opt/data/pglib_opf_$(case).m")
f = form == "ac" ? solve_ac_opf : solve_dc_opf
t_first = @elapsed result = f(data, solver)        # includes JIT compilation
t_warm = @elapsed result2 = f(data, solver)        # compiled code, same input
deps = Pkg.dependencies()
versions = Dict(n => string(d.version) for (u, d) in deps for n in [d.name] if n in ("PowerModels", "Ipopt", "JuMP", "MathOptInterface", "Ipopt_jll", "JSON"))
versions["julia"] = string(VERSION)
mkpath("outputs")
out = Dict("case" => case, "formulation" => form, "termination_status" => string(result["termination_status"]),
           "primal_status" => string(result["primal_status"]), "objective" => result["objective"],
           "objective_warm_rerun" => result2["objective"], "solver_reported_solve_time_s" => result["solve_time"],
           "seconds_package_load" => t_load, "seconds_parse" => t_parse, "seconds_first_solve_with_compilation" => t_first,
           "seconds_warm_solve" => t_warm, "ipopt_options" => Dict("print_level" => 0, "tol" => 1e-8, "max_iter" => 3000),
           "versions" => versions, "base_mva" => data["baseMVA"], "solution" => result["solution"])
open("outputs/solution-$(case)-$(form).json", "w") do io
    JSON.print(io, out, 1)
end
println(case, " ", form, " ", out["termination_status"], " ", out["objective"], " first=", round(t_first, digits=2), "s warm=", round(t_warm, digits=3), "s")
