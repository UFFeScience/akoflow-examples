using DelimitedFiles
const OUT = "outputs"
mkpath(OUT)
const TGRID = collect(range(0.68,0.91,length=13))
const MGRID = collect(range(0.00220,0.00278,length=15))
function locate(name)
    direct=joinpath(OUT,name)
    isfile(direct) && return direct
    candidates=[joinpath(r,name) for (r,ds,fs) in walkdir("inputs") if name in fs]
    isempty(candidates) && error("Missing "*name)
    first(candidates)
end
function make_csv(name,header,data)
    open(joinpath(OUT,name),"w") do io
        println(io,header)
        writedlm(io,data,',')
    end
end
read_csv(name)=readdlm(locate(name),',',Float64;header=true)[1]
function scan(kind)
    @eval using Newtrinos
    @eval using DensityInterface: logdensityof
    Base.invokelatest(scan_loaded,kind)
end
function scan_loaded(kind)
    experiment = kind == "icecube" ? (deepcore=Newtrinos.deepcore.configure(),) :
                                     (dayabay=Newtrinos.dayabay.configure(),)
    p = Newtrinos.get_params(experiment)
    ll = Newtrinos.generate_likelihood(experiment)
    grid=read_csv("scan-grid.csv")
    v=[logdensityof(ll,merge(p,(θ₂₃=t,Δm²₃₁=m))) for (t,m) in eachrow(grid)]
    # Identity mixing also removes oscillations without making the eigenvalues degenerate.
    z=logdensityof(ll,merge(p,(θ₁₂=0.,θ₁₃=0.,θ₂₃=0.)))
    make_csv(kind*"-scan.csv","theta23_rad,dm31_ev2,log_likelihood",hcat(grid,v))
    make_csv(kind*"-null.csv","log_likelihood",reshape([z],1,1))
    println(kind," default-reference log likelihood ",logdensityof(ll,p))
end
function combine()
    a,b=read_csv("icecube-scan.csv"),read_csv("dayabay-scan.csv")
    @assert a[:,1:2]==b[:,1:2]
    j=a[:,3]+b[:,3]
    z=only(read_csv("icecube-null.csv"))+only(read_csv("dayabay-null.csv"))
    make_csv("joint-scan.csv","theta23_rad,dm31_ev2,log_likelihood",hcat(a[:,1:2],j))
    ids=map(argmax,(a[:,3],b[:,3],j))
    best=maximum(j)
    allfinite=all(isfinite,a)&&all(isfinite,b)&&all(isfinite,j)&&isfinite(z)
    make_csv("best-grid-points.csv","experiment_id,theta23_rad,dm31_ev2,log_likelihood",
        hcat(1:3,a[collect(ids),1:2],[a[ids[1],3],b[ids[2],3],best]))
    make_csv("validation.csv","finite,joint_theta_rad,joint_dm31_ev2,null_delta_deviance,null_worse",
        reshape([Float64(allfinite),a[ids[3],1],a[ids[3],2],2*(best-z),Float64(z<best)],1,:))
end
function render()
    @eval using CairoMakie
    Base.invokelatest(render_loaded)
end
function render_loaded()
    a,b,j=map(read_csv,("icecube-scan.csv","dayabay-scan.csv","joint-scan.csv"))
    fig=Figure(size=(1300,490))
    for (i,(dat,title)) in enumerate(zip((a,b,j),("IceCube DeepCore","Daya Bay","Joint likelihood")))
        ax=Axis(fig[1,i],title=title,xlabel="θ₂₃ (rad)",ylabel="Δm²₃₁ (10⁻³ eV²)")
        score=reshape(2 .* (maximum(dat[:,3]).-dat[:,3]),length(TGRID),length(MGRID))
        h=heatmap!(ax,TGRID,1e3 .* MGRID,score,colormap=:viridis,colorrange=(0,16))
        if maximum(score)>2.30
            contour!(ax,TGRID,1e3 .* MGRID,score,levels=[2.30,4.61,9.21],color=:white,linewidth=1)
        end
        k=argmax(dat[:,3])
        scatter!(ax,[dat[k,1]],[1e3*dat[k,2]],color=:red,marker=:star5,markersize=18)
        i==3 && Colorbar(fig[1,4],h,label="2 Δ log likelihood")
    end
    save(joinpath(OUT,"likelihood-surfaces.png"),fig)
    fig=Figure(size=(780,470))
    ax=Axis(fig[1,1],xlabel="Δm²₃₁ (10⁻³ eV²)",ylabel="2 Δ log likelihood",title="Grid-minimized mass-splitting slices")
    for (dat,lab,color) in zip((a,b,j),("IceCube","Daya Bay","Joint"),(:dodgerblue,:darkorange,:black))
        z=reshape(2 .* (maximum(dat[:,3]).-dat[:,3]),length(TGRID),length(MGRID))
        lines!(ax,1e3 .* MGRID,vec(minimum(z;dims=1)),label=lab,color=color,linewidth=3)
    end
    axislegend(ax)
    save(joinpath(OUT,"mass-splitting-slices.png"),fig)
end
mode=only(ARGS)
if mode=="prepare"
    make_csv("scan-grid.csv","theta23_rad,dm31_ev2",hcat(repeat(TGRID,outer=length(MGRID)),repeat(MGRID,inner=length(TGRID))))
elseif mode=="icecube" || mode=="dayabay"
    scan(mode)
elseif mode=="combine"
    combine()
elseif mode=="render"
    render()
else
    error("Unknown mode "*mode)
end
