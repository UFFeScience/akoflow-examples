using Eegle, JSON3, Random, LinearAlgebra, Statistics

const OUT = "outputs"
mkpath(OUT)
BLAS.set_num_threads(1)
const FS = 250
const NS = 500
const CH = 16
const N = 120
const BANDS = [(8,12), (13,30), (8,30)]
const SHRINK = [0.0, 0.05, 0.20]
const ML = Eegle.PosDefManifoldML
const PM = Eegle.PosDefManifold
const CovVector = PM.ℍVector

path(name) = joinpath(OUT,name)
json(name, x) = open(f -> JSON3.write(f, x), path(name), "w")
load(name) = JSON3.read(read(path(name),String))
function csv(name,header,rows)
    open(path(name),"w") do f
        println(f,join(header,","))
        for row in rows
            println(f,join(row,","))
        end
    end
end

function stage()
    rng=MersenneTwister(42)
    t=(0:NS-1)./FS
    labels=shuffle(rng,repeat([1,2],N÷2))
    shuffled=shuffle(MersenneTwister(404),labels)
    coords=range(-1,1;length=CH)
    field(x) = normalize(exp.(-((coords .- x)./0.23).^2))
    mu=[field(-.56),field(.56)]
    beta=[field(-.21),field(.21)]
    signal=Array{Float64}(undef,NS,CH,N)
    for i in 1:N
        c=labels[i]
        scale=.8+.4*rand(rng)
        fmu=10+0.45*randn(rng)
        fbeta=20+1.0*randn(rng)
        wave(f)=sin.(2π*f.*t .+ 2π*rand(rng))
        # Equal nominal band energies across classes; class identity is spatial.
        signal[:,:,i] = 0.85 .*randn(rng,NS,CH) +
             scale.*(1.8 .*wave(fmu)*mu[c]' + 1.30 .*wave(fbeta)*beta[c]') +
             0.45 .*wave(50)*normalize(ones(CH))'
    end
    Eegle.NPZ.npzwrite(path("epochs.npz"),Dict("epochs"=>signal,"labels"=>labels,"shuffled"=>shuffled))
    json("spec.json",(epochs=N,channels=CH,samples_per_epoch=NS,fs_hz=FS,seed=42,
                      shuffle_seed=404,class_distribution=[60,60],datatype="synthetic EEG, arbitrary units"))
end

function covariances(data, band, alpha)
    filt=Eegle.DSP.digitalfilter(Eegle.DSP.Bandpass(band[1]/(FS/2),band[2]/(FS/2)),Eegle.DSP.Butterworth(4))
    CovVector([begin
        X=Eegle.DSP.filtfilt(filt,data[:,:,i])
        X .-= mean(X;dims=1)
        C=Matrix(Eegle.BCI.covmat(X;covtype=Eegle.SCM))
        PM.ℍ((1-alpha)*C+(alpha*tr(C)/CH)*I)
    end for i in axes(data,3)])
end

function fold_ids(y)
    out=zeros(Int,length(y))
    rng=MersenneTwister(42)
    for cl in (1,2)
        idx=shuffle(rng,findall(==(cl),y))
        for (j,i) in enumerate(idx)
            out[i]=mod1(j,5)
        end
    end
    out
end

fisher(A,B)=norm(log.(eigvals(Symmetric(Matrix(A)),Symmetric(Matrix(B)))))
function evaluate(C, y)
    folds=fold_ids(y)
    pred=zeros(Int,length(y))
    dist=zeros(Float64,length(y),2)
    min_eig=minimum(minimum(eigvals(c)) for c in C)
    max_asym=maximum(norm(Matrix(c)-Matrix(c)') for c in C)
    is_finite=all(c->all(isfinite,c),C)
    mfirst=zeros(Float64,CH,CH,2)
    for fold in 1:5
        test=findall(==(fold),folds)
        train=findall(!=(fold),folds)
        model=ML.fit(ML.MDM(PM.Fisher),C[train],y[train]; verbose=false,⏩=false)
        pred[test]=ML.predict(model,C[test],:labels; verbose=false,⏩=false)
        for c in 1:2
            m=model.means[c]
            min_eig=min(min_eig,minimum(eigvals(m)))
            max_asym=max(max_asym,norm(Matrix(m)-Matrix(m)'))
            is_finite &= all(isfinite,m)
            if fold==1
                mfirst[:,:,c]=Matrix(m)
            end
            for j in test
                dist[j,c]=fisher(C[j],m)
            end
        end
    end
    fold_score = [mean(mean(pred[j]==c for j in eachindex(y) if y[j]==c && folds[j]==f) for c in (1,2)) for f in 1:5]
    summary=(balanced_accuracy=mean(fold_score),fold_scores=fold_score,
             min_eigenvalue=min_eig,max_asymmetry=max_asym,finite=is_finite && all(isfinite,dist),
             mean_true_distance=mean(dist[i,y[i]] for i in eachindex(y)),
             mean_other_distance=mean(dist[i,3-y[i]] for i in eachindex(y)))
    summary,folds,pred,dist,mfirst
end

function reference(shuffle_labels=false)
    d=Eegle.NPZ.npzread(path("epochs.npz"))
    y=Int.(d[shuffle_labels ? "shuffled" : "labels"])
    summary,folds,pred,dist,means=evaluate(covariances(d["epochs"],(8,30),0.05),y)
    stem=shuffle_labels ? "null" : "baseline"
    json(stem*".json",summary)
    csv(stem*"-predictions.csv",["epoch","fold","expected","predicted","distance_class_1","distance_class_2"],
        ((i,folds[i],y[i],pred[i],dist[i,1],dist[i,2]) for i in eachindex(y)))
    if !shuffle_labels
        Eegle.NPZ.npzwrite(path("means.npz"),Dict("means"=>means))
    end
end

function sweep()
    d=Eegle.NPZ.npzread(path("epochs.npz"))
    y=Int.(d["labels"])
    rows=[]
    for band in BANDS, alpha in SHRINK
        z,_,_,_,_=evaluate(covariances(d["epochs"],band,alpha),y)
        push!(rows,(band[1],band[2],alpha,z.balanced_accuracy,z.min_eigenvalue,z.max_asymmetry,
                    Int(z.finite),z.mean_true_distance,z.mean_other_distance))
    end
    csv("sweep.csv",["low_hz","high_hz","shrinkage","balanced_accuracy","min_eigenvalue",
                     "max_asymmetry","finite","mean_true_distance","mean_other_distance"],rows)
end

function report()
    b,n=load("baseline.json"),load("null.json")
    rows=[parse.(Float64,split(line,',')) for line in readlines(path("sweep.csv"))[2:end]]
    checks=(baseline_at_least_85_percent=b.balanced_accuracy>=.85,
            all_covariances_and_means_spd=all(x->x.finite && x.min_eigenvalue>0 && x.max_asymmetry<=1e-10,(b,n)) &&
                                         all(r->r[7]==1 && r[5]>0 && r[6]<=1e-10,rows),
            complete_finite_nine_cell_sweep=length(rows)==9 && all(r->all(isfinite,r),rows),
            permuted_labels_within_chance_band=.35<=n.balanced_accuracy<=.65)
    json("validation.json",(checks=checks,baseline=b,null=n))
end

action=ARGS[1]
action=="stage" ? stage() : action=="baseline" ? reference() : action=="null" ? reference(true) :
    action=="sweep" ? sweep() : action=="report" ? report() : error("Unknown activity "*action)
