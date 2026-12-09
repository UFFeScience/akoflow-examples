# Synthetic survey analogue of the AgePopDenom Gamma age model.
options(digits=12)
set.seed(42)
out <- "outputs"
dir.create(out,showWarnings=FALSE)
save_result <- function(x,name) saveRDS(x,file.path(out,name))
load_input <- function(name) {
  files <- c(file.path(out,name),list.files("inputs",pattern=paste0("^",name,"$"),full.names=TRUE,recursive=TRUE))
  files <- files[file.exists(files)]
  if (!length(files)) stop("Missing input: ",name)
  readRDS(files[1])
}
prob <- function(s,h) pgamma(5,shape=exp(h),scale=exp(s))/pgamma(100,shape=exp(h),scale=exp(s))
distance <- function(x,y=x) sqrt(outer(x$x,y$x,"-")^2+outer(x$y,y$y,"-")^2)
gamma_fit <- function(ages) {
  init <- c(log(var(ages)/mean(ages)),log(mean(ages)^2/var(ages)))
  opt <- optim(init,function(z) -sum(dgamma(ages,shape=exp(z[2]),scale=exp(z[1]),log=TRUE)) +
      length(ages)*pgamma(100,shape=exp(z[2]),scale=exp(z[1]),log.p=TRUE),hessian=TRUE)
  V <- solve(opt$hessian)
  c(opt$par,V[1,1],V[1,2],V[2,2])
}
prepare <- function() {
  g <- expand.grid(x=seq(0,95,5),y=seq(0,95,5))
  g$urban <- as.integer((g$x-62)^2+(g$y-57)^2<30^2)
  g$population <- round(120+500*g$urban+150*(1+sin(g$x/24)*sin(g$y/19)))
  K <- exp(-distance(g)/26)
  latent <- drop(t(chol(K+diag(1e-8,nrow(g)))) %*% rnorm(nrow(g)))*0.37
  g$s <- log(15)-0.18*g$urban+latent
  g$h <- log(2.2)+0.26*g$urban-0.7*latent
  g$truth <- prob(g$s,g$h)
  fixed <- sample(seq_len(nrow(g)),56)
  surveys <- lapply(fixed,function(i) {
    u <- runif(420,0,pgamma(100,shape=exp(g$h[i]),scale=exp(g$s[i])))
    qgamma(u,shape=exp(g$h[i]),scale=exp(g$s[i]))
  })
  estimates <- t(vapply(surveys,gamma_fit,numeric(5)))
  save_result(list(grid=g,locations=fixed,surveys=surveys,estimates=estimates),"survey.rds")
  write.csv(g,file.path(out,"synthetic-grid.csv"),row.names=FALSE)
}
fit <- function(d,n) {
  library(TMB)
  dyn.load("/app/model.so")
  on.exit(dyn.unload("/app/model.so"))
  g <- d$grid
  idx <- d$locations[seq_len(n)]
  s <- g[idx,]
  y <- d$estimates[seq_len(n),,drop=FALSE]
  X <- cbind(1,s$urban); Xg <- cbind(1,g$urban)
  data <- list(design_scale=X,design_shape=X,y=c(y[,1],y[,2]),dist_matrix=distance(s),
               b1=y[,3],c=y[,4],b2=y[,5])
  p <- list(beta1=c(log(15),0),beta2=c(log(2.2),0),gamma=-0.7,
            log_sigma2=log(0.1),log_phi=log(25),log_tau2_1=0)
  obj <- MakeADFun(data,p,DLL="model",silent=TRUE)
  opt <- nlminb(obj$par,obj$fn,obj$gr,
    lower=c(-2,-3,-2,-3,-2,log(0.002),log(4),log(0.25)),
    upper=c(6,3,4,3,2,log(2),log(130),log(8)),
    control=list(eval.max=300,iter.max=250))
  q <- obj$env$parList(opt$par)
  K <- function(a,b=a) exp(q$log_sigma2-distance(a,b)/exp(q$log_phi))
  cov0 <- K(s); cov1 <- K(g,s)
  noise <- exp(q$log_tau2_1)
  S <- rbind(cbind(cov0+diag(noise*y[,3],n),q$gamma*cov0+diag(noise*y[,4],n)),
             cbind(q$gamma*cov0+diag(noise*y[,4],n),q$gamma^2*cov0+diag(noise*y[,5],n)))
  C <- cov1 %*% cbind(diag(n),q$gamma*diag(n))
  R <- chol(S+diag(1e-6,2*n))
  latent <- drop(C %*% backsolve(R,forwardsolve(t(R),data$y-c(X%*%q$beta1,X%*%q$beta2))))
  sd <- sqrt(pmax(0,exp(q$log_sigma2)-rowSums(t(forwardsolve(t(R),t(C)))^2)))
  mu_s <- drop(Xg%*%q$beta1)+latent; mu_h <- drop(Xg%*%q$beta2)+q$gamma*latent
  p0 <- prob(mu_s,mu_h)
  bands <- t(vapply(seq_len(nrow(g)),function(i) {
    offset <- qnorm(ppoints(201))*sd[i]
    quantile(prob(mu_s[i]+offset,mu_h[i]+q$gamma*offset),c(.025,.975),names=FALSE)
  },numeric(2)))
  med <- function(s,h) qgamma(0.5*pgamma(100,shape=exp(h),scale=exp(s)),shape=exp(h),scale=exp(s))
  median <- med(mu_s,mu_h)
  # Evaluate prediction away from observed survey locations, on a common domain.
  test <- setdiff(seq_len(nrow(g)),d$locations)
  err <- p0[test]-g$truth[test]
  annual <- t(vapply(seq_len(nrow(g)),function(i) {
    cdf <- pgamma(0:100,shape=exp(mu_h[i]),scale=exp(mu_s[i]))
    diff(cdf/tail(cdf,1))
  },numeric(100)))
  mass <- rowSums(annual)
  list(s=mu_s,h=mu_h,p=p0,median=median,lower=bands[,1],upper=bands[,2],annual=annual,latent_sd=sd,cross_loading=q$gamma,mass=mass,
       summary=c(n=n,mae=mean(abs(err)),rmse=sqrt(mean(err^2)),
         median_rmse=sqrt(mean((median[test]-med(g$s,g$h)[test])^2)),
         coverage=mean(g$truth[test]>=bands[test,1]&g$truth[test]<=bands[test,2]),
         convergence=opt$convergence,range_km=exp(q$log_phi)))
}
nullfit <- function(d) {
  p <- gamma_fit(unlist(d$surveys[1:36]))
  test <- setdiff(seq_len(nrow(d$grid)),d$locations)
  pred <- prob(p[1],p[2])
  list(p=pred,rmse=sqrt(mean((pred-d$grid$truth[test])^2)),s=p[1],h=p[2])
}
collect <- function() {
  b <- load_input("baseline.rds"); n <- load_input("null.rds")
  a <- rbind(load_input("sparse.rds")$summary,b$summary,load_input("dense.rds")$summary)
  write.csv(a,file.path(out,"density-sweep.csv"),row.names=FALSE)
  gain <- 1-b$summary["rmse"]/n$rmse
  checks <- c(recovery=b$summary["mae"]<=.03&&max(abs(b$mass-1))<=1e-6,
             spatial_gain=gain>=.15,coverage=b$summary["coverage"]>=.85&&b$summary["coverage"]<=.99,
             sweep=all(a[-1,"rmse"]<=a[1,"rmse"]))
  write.csv(data.frame(check=names(checks),passed=unname(checks)),file.path(out,"validation.csv"),row.names=FALSE)
  write.csv(data.frame(as.list(b$summary),null_rmse=n$rmse,spatial_gain=unname(gain)),
            file.path(out,"metrics.csv"),row.names=FALSE)
}
render <- function(d) {
  g <- d$grid; b <- load_input("baseline.rds"); n <- load_input("null.rds")
  a <- rbind(load_input("sparse.rds")$summary,b$summary,load_input("dense.rds")$summary)
  map <- function(z,t,col=viridisLite::viridis(48),rng=range(z)) {
    if (diff(rng)==0) rng <- rng+c(-1,1)*1e-4
    image(sort(unique(g$x)),sort(unique(g$y)),matrix(z,20),col=col,zlim=rng,main=t,
          xlab="East (km)",ylab="North (km)",asp=1)
  }
  png(file.path(out,"synthetic-inputs.png"),width=1120,height=480,res=125)
  par(mfrow=c(1,2))
  map(g$population,"Synthetic population counts")
  map(g$urban,"Urban mask and sampled clusters")
  points(g$x[d$locations],g$y[d$locations],pch=21,bg="white",cex=.65)
  dev.off()
  png(file.path(out,"age-proportion-maps.png"),width=1500,height=500,res=125)
  par(mfrow=c(1,3)); rng <- range(c(g$truth,b$p,n$p))
  map(g$truth,"True under-5 share",rng=rng)
  map(b$p,"Spatial estimate",rng=rng)
  map(rep(n$p,nrow(g)),"Homogeneous control",rng=rng)
  dev.off()
  png(file.path(out,"density-sweep-rmse.png"),width=1140,height=490,res=125)
  par(mfrow=c(1,2))
  plot(a[,"n"],a[,"rmse"],type="b",pch=19,xlab="Survey clusters",ylab="Under-5 RMSE"); abline(h=n$rmse,lty=2)
  plot(a[,"n"],a[,"coverage"],type="b",pch=19,ylim=c(0,1),xlab="Survey clusters",ylab="95% interval coverage"); abline(h=.95,lty=2)
  dev.off()
  bin_age <- function(s,h) {
    q <- pgamma(seq(0,100,5),shape=exp(h),scale=exp(s))
    diff(q/tail(q,1))
  }
  png(file.path(out,"age-structure.png"),width=1140,height=490,res=125)
  par(mfrow=c(1,2))
  mids <- seq(2.5,97.5,5)
  for (urban in 0:1) {
    grp <- which(g$urban==urban)
    weighted <- function(s,h) drop(vapply(grp,function(i) bin_age(s[i],h[i]),numeric(20)) %*%
                                       (g$population[grp]/sum(g$population[grp])))
    exact <- weighted(g$s,g$h); fit <- weighted(b$s,b$h)
    plot(mids,exact,type="b",pch=16,ylim=range(c(0,exact,fit)),xlab="Age (years)",
         ylab="Population share per five years",main=c("Rural cells","Urban cells")[urban+1])
    lines(mids,fit,type="b",pch=1,col="steelblue")
    legend("topright",c("Truth","Spatial"),col=c("black","steelblue"),lty=1,bty="n")
  }
  dev.off()
}
mode <- commandArgs(TRUE)[1]
if(mode=="prepare") prepare() else if(mode=="report") collect() else {
  d <- load_input("survey.rds")
  switch(mode,baseline={
      b <- fit(d,36)
      save_result(b,"baseline.rds")
      age_names <- paste0("age_",0:99)
      colnames(b$annual) <- age_names
      bin_limits <- c(0,5,15,50,100)
      draws <- qnorm(ppoints(201))
      brackets <- t(vapply(seq_len(nrow(d$grid)),function(i) {
        z <- b$latent_sd[i]*draws
        cdf <- function(age) pgamma(age,shape=exp(b$h[i]+b$cross_loading*z),scale=exp(b$s[i]+z))
        q <- vapply(bin_limits,cdf,numeric(length(z)))
        q <- q/q[,5]
        m <- q[,2:5]-q[,1:4]
        as.vector(vapply(seq_len(4),function(j) c(m[101,j],quantile(m[,j],c(.025,.975),names=FALSE)),numeric(3)))
      },numeric(12)))
      colnames(brackets) <- as.vector(outer(c("estimate","lower","upper"),c("0_4","5_14","15_49","50_99"),paste,sep="_"))
      write.csv(cbind(d$grid[,c("x","y","urban","population")],brackets,b$annual),file.path(out,"age-proportions.csv"),row.names=FALSE)
    },
    sparse=save_result(fit(d,18),"sparse.rds"),dense=save_result(fit(d,56),"dense.rds"),
    null=save_result(nullfit(d),"null.rds"),render=render(d),stop("Unknown activity"))
}
