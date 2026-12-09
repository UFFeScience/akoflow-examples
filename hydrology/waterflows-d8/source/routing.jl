using WhereTheWaterFlows
using DelimitedFiles

const OUT="outputs"
mkpath(OUT)
const DEPTHS=(0,4,12,24)
const SIZES=(64,128,256)

function terrain(n, depth)
    x=range(0.,1.;length=n)
    [100-34*a + 7*cos(4*pi*b) + 2.2*sin(5*pi*a)*sin(3*pi*b) -
        depth*exp(-((a-.42)^2+(b-.27)^2)/.0025) -
        .75*depth*exp(-((a-.66)^2+(b-.73)^2)/.0015)
        for a in x, b in x]
end

function metrics(r,n)
    boundary=sum(r.area[i] for i in r.sinks if any(k->k==1 || k==n,Tuple(i));init=0.)
    uncovered=count(k->k<1 || k>length(r.sinks),r.c)
    interior=count(i->all(k->1<k<n,Tuple(i)) && r.nout[i]==0,CartesianIndices(r.area))
    return boundary,uncovered,interior,maximum(r.area)
end

function save(name,a)
    writedlm(joinpath(OUT,name*".csv"),a,',')
end

function baseline()
    n=256
    z=terrain(n,12)
    a=waterflows(z;drain_pits=false)
    b=waterflows(z;drain_pits=true)
    for (name,val) in (("dem",z),("before",a.area),("after",b.area),("catchments",b.c))
        save(name,val)
    end
    open(joinpath(OUT,"baseline.csv"),"w") do io
        println(io,"breached,n,boundary_area,uncovered,interior_outlets,largest_area")
        println(io,join((false,n,metrics(a,n)...),','))
        println(io,join((true,n,metrics(b,n)...),','))
    end
end

function sweep()
    open(joinpath(OUT,"sweep.csv"),"w") do io
        println(io,"n,pit_depth,breached,boundary_area,uncovered,interior_outlets,largest_area")
        for n in SIZES, d in DEPTHS, breach in (false,true)
            r=waterflows(terrain(n,d);drain_pits=breach)
            println(io,join((n,d,breach,metrics(r,n)...),','))
            if n==128 && breach
                save("depth-$d",r.area)
            end
        end
    end
end

function ramp()
    n=96
    dem=[-Float64(i) for i in 1:n,j in 1:n]
    r=waterflows(dem;drain_pits=true)
    maxerr=maximum(abs(r.area[i,j]-(i-1)) for i in 2:n-1,j in 2:n-1)
    open(joinpath(OUT,"ramp.csv"),"w") do io
        println(io,"n,boundary_area,uncovered,interior_outlets,largest_area,max_interior_error")
        println(io,join((n,metrics(r,n)...,maxerr),','))
    end
end

Dict("baseline"=>baseline,"sweep"=>sweep,"ramp"=>ramp)[ARGS[1]]()
