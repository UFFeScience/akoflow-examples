using HAdaptiveIntegration

const OUT = "outputs"
mkpath(OUT)
const SHAPES = ("triangle", "square", "tetrahedron", "cube")
const RTOLS = (1e-3, 1e-5, 1e-7, 1e-9)
const ALPHAS = (0., .5, .8)
const CAP = 12000
const HEADER = "shape,method,integrand,alpha,rtol,exact,estimate,estimated_error,absolute_error,evaluations,subdivisions,met_estimated_tolerance"

function domain(s)
    s == "triangle" && return Triangle((0.,0.),(1.,0.),(0.,1.))
    s == "square" && return Rectangle((0.,0.),(1.,1.))
    s == "tetrahedron" && return Tetrahedron((0.,0.,0.),(1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
    return Cuboid((0.,0.,0.),(1.,1.,1.))
end

function integrand(s, kind, a)
    simplex = s in ("triangle","tetrahedron")
    d = s in ("triangle","square") ? 2 : 3
    if kind == "smooth"
        exact = simplex ? (d == 2 ? exp(1)-2 : exp(1)-2.5) : expm1(1.)
        return (x -> exp(x[1])), exact
    elseif kind == "singular"
        exact = 1/prod(j-a for j in 1:(simplex ? d : 1))
        return (x -> x[1]^(-a)), exact
    end
    vol = simplex ? 1/factorial(d) : 1.
    # 1 + x₁² + x₁x₂
    exact = simplex ? vol*(1+3/((d+1)*(d+2))) : 1+1/3+1/4
    return (x -> 1+x[1]^2+x[1]*x[2]), exact
end

function row(io,s,kind,a,tol)
    f,exact=integrand(s,kind,a)
    calls=Ref(0)
    subs=Ref(0)
    counted(x)=(calls[]+=1;f(x))
    cb(_,_,n,_buf)=(subs[]=n;nothing)
    val,err=integrate(counted,domain(s); rtol=tol, maxsubdiv=CAP,callback=cb)
    println(io,join((s,"adaptive",kind,a,tol,exact,val,err,abs(val-exact),
                    calls[],subs[],err<=tol*abs(val)),","))
end

function uniform(io,s,a,n)
    f,exact=integrand(s,"singular",a)
    tr=s=="triangle"
    val=sum(begin
        x=(i-.5)/n
        y=(j-.5)/n
        f((x,tr ? (1-x)*y : y))*(tr ? 1-x : 1)
    end for i in 1:n, j in 1:n)/n^2
    println(io,join((s,"uniform","singular",a,"",exact,val,"",abs(val-exact),n^2,"",""),","))
end

step=ARGS[1]
open(joinpath(OUT,step*".csv"),"w") do io
    println(io,HEADER)
    if step=="baseline"
        for s in SHAPES
            row(io,s,"smooth",0.,1e-8)
            row(io,s,"singular",.5,1e-8)
        end
    elseif step=="sweep"
        for s in SHAPES[1:2], a in ALPHAS
            for tol in RTOLS
                row(io,s,"singular",a,tol)
            end
            for n in (8,32,128,512)
                uniform(io,s,a,n)
            end
        end
    elseif step=="polynomial"
        for s in SHAPES
            row(io,s,"polynomial",0.,1e-11)
        end
    else
        error("unknown activity: "*step)
    end
end
