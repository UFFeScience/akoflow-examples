# SPDX-License-Identifier: GPL-3.0-or-later
suppressPackageStartupMessages(library(data.table))
setDTthreads(1)
for (file in c("atl_check_data","atl_simple_dist","atl_patch_dist","atl_get_speed","atl_median_smooth","atl_res_patch")) {
  source(file.path("/app", paste0(file, ".R")))
}
dir.create("outputs", showWarnings=FALSE)
path <- function(name) file.path("outputs",name)
read <- function(name) fread(path(name))
save_json <- function(value,name) jsonlite::write_json(value,path(name),auto_unbox=TRUE,pretty=TRUE,digits=16)
load_json <- function(name) jsonlite::read_json(path(name),simplifyVector=TRUE)
save_csv <- function(value,name) fwrite(value,path(name))
epoch <- 1796774400
colour <- c("#03847e","#365db7","#ad5248")
device <- function(name,w=920,h=540) ragg::agg_png(path(name),width=w,height=h,res=120)
stage <- function() {
  set.seed(20261209)
  centres <- data.table(patch=1:3, x=c(0,400,720), y=c(0,0,240))
  dwell <- rep(1160L,3)
  blocks <- list()
  for (i in 1:3) {
    blocks[[2*i-1]] <- data.table(x=rep(centres$x[i],dwell[i]),y=rep(centres$y[i],dwell[i]),phase=i,dt=2)
    if (i < 3) {
      w <- (1:60)/61
      blocks[[2*i]] <- data.table(x=(1-w)*centres$x[i]+w*centres$x[i+1],
                                 y=(1-w)*centres$y[i]+w*centres$y[i+1],phase=0L,dt=1)
    }
  }
  d <- rbindlist(blocks)
  d[, `:=`(fix=.I,tag="synthetic",time=epoch+cumsum(dt),injected=FALSE)]
  centres[,duration_s := d[phase>0,.(duration=max(time)-min(time)),by=phase]$duration]
  selected <- sample(seq(7L,nrow(d)-6L,by=7L),size=180L)
  d[, `:=`(x=x+rnorm(.N,0,5),y=y+rnorm(.N,0,5))]
  phi <- runif(length(selected),0,2*pi)
  d[selected,`:=`(x=x+200*cos(phi),y=y+200*sin(phi),injected=TRUE)]
  # Uniform 8 m/s, below every outlier cutoff but above the residence speed.
  n <- data.table(fix=1:1800,tag="transit",time=epoch+1:1800,x=8*(0:1799),y=0,injected=FALSE)
  save_csv(d,"raw.csv")
  save_csv(n,"control.csv")
  save_csv(centres,"truth.csv")
  device("input.png")
  plot(d$x,d$y,pch=16,cex=.33,col="#66819655",asp=1,xlab="Local east (m)",ylab="Local north (m)",
       main="Synthetic telemetry input: 3,600 fixes")
  points(d[injected==TRUE,x],d[injected==TRUE,y],pch=1,cex=.6,col="#cf564a")
  points(centres$x,centres$y,pch=4,lwd=3,col="#111b26",cex=1.3)
  legend("topleft",c("Measured fix","Injected spike","Known stop"),pch=c(16,1,4),
         col=c("#668196","#cf564a","#111b26"),bty="n")
  dev.off()
}
pipeline <- function(raw,vmax,buffer) {
  scored <- atl_get_speed(copy(raw))
  clean <- scored[!(fcoalesce(speed_in > vmax,FALSE) & fcoalesce(speed_out > vmax,FALSE))]
  smooth <- atl_median_smooth(clean,moving_window=21)
  scored_smooth <- atl_get_speed(copy(smooth))
  # Match the upstream proto-bout boundaries. The kernel assumes at least one
  # qualifying bout when it summarises the candidates, so an empty set is
  # returned directly rather than treating an upstream error as a negative.
  gap <- c(Inf,diff(scored_smooth$time))
  distance <- c(Inf,sqrt(diff(scored_smooth$x)^2+diff(scored_smooth$y)^2))
  proto <- cumsum(seq_along(gap)==1 | distance > buffer | gap > 300 |
                    fifelse(is.finite(gap),distance/gap,Inf)>3)
  candidates <- scored_smooth[, .(count=.N, duration=max(time)-min(time)),by=proto]
  if (any(candidates$count>=2 & candidates$duration>60)) {
    segmented <- atl_res_patch(smooth,max_speed=3,lim_spat_indep=buffer,lim_time_indep=5,
                               min_fixes=2,min_duration=60)
    if (is.null(segmented) || !"patch" %in% names(segmented)) stop("Segmentation failed despite qualifying bouts")
  } else {
    segmented <- smooth[,patch:=NA_character_]
  }
  patches <- segmented[!is.na(patch),.(x=median(x),y=median(y),duration_s=max(time)-min(time),fixes=.N),by=patch]
  list(track=segmented,patches=patches,outlier_recall=if (any(raw$injected)) 1-sum(segmented$injected)/sum(raw$injected) else NA_real_)
}
compare <- function(patches,truth) {
  if (!nrow(patches)) return(list(rmse=NA_real_,worst=NA_real_,distinct=0L, false_splits=0L))
  dist <- sqrt(outer(patches$x,truth$x,"-")^2+outer(patches$y,truth$y,"-")^2)
  near <- apply(dist,1,which.min)
  err <- dist[cbind(seq_len(nrow(patches)),near)]
  list(rmse=sqrt(mean(err^2)),worst=max(err),distinct=length(unique(near)),false_splits=length(near)-length(unique(near)))
}
baseline <- function() {
  raw <- read("raw.csv")
  truth <- read("truth.csv")
  out <- pipeline(raw,20,50)
  save_csv(out$patches,"patches.csv")
  save_csv(out$track,"clean.csv")
  errors <- compare(out$patches,truth)
  save_json(c(errors,list(patches=nrow(out$patches),detected_s=sum(out$patches$duration_s),
                           expected_s=sum(truth$duration_s),outlier_recall=out$outlier_recall)),"baseline.json")
}
sweep <- function() {
  raw <- read("raw.csv")
  truth <- read("truth.csv")
  grid <- CJ(vmax=c(10,20,35),buffer=c(25,50,100))
  rows <- lapply(seq_len(nrow(grid)),function(i) {
    elapsed <- system.time(out <- pipeline(raw,grid$vmax[i],grid$buffer[i]))[["elapsed"]]
    e <- compare(out$patches,truth)
    data.table(grid[i],patches=nrow(out$patches),centroid_rmse_m=e$rmse,distinct=e$distinct,
               false_splits=e$false_splits,outlier_recall=out$outlier_recall,runtime_s=elapsed)
  })
  save_csv(rbindlist(rows),"sweep.csv")
}
null <- function() {
  d <- read("control.csv")
  out <- pipeline(d,20,50)
  save_json(list(patches=nrow(out$patches),retained=nrow(out$track),input=nrow(d)),"null.json")
}
report <- function() {
  b <- load_json("baseline.json")
  n <- load_json("null.json")
  s <- read("sweep.csv")
  checks <- list(
    baseline_three_distinct_patches=b$patches==3 && b$distinct==3,
    centroid_error_within_15m=is.numeric(b$worst) && b$worst<=15,
    total_residence_within_10pct=abs(b$detected_s-b$expected_s)<=.1*b$expected_s,
    at_least_95pct_spikes_removed=b$outlier_recall>=.95,
    all_nine_finite=nrow(s)==9 && all(is.finite(s$centroid_rmse_m)) &&
      all(is.finite(s$outlier_recall)) && all(is.finite(s$runtime_s)),
    no_distinct_patches_merged_at_tight_buffer=all(s[buffer==25,distinct]==3),
    null_zero_patches=n$patches==0
  )
  save_json(list(checks=checks,baseline=b,null=n),"validation.json")
}
render <- function() {
  clean <- read("clean.csv")
  centres <- read("truth.csv")
  p <- read("patches.csv")
  device("patches.png")
  plot(clean$x,clean$y,type="l",col="#708897",asp=1,xlab="Local east (m)",ylab="Local north (m)",
       main="Cleaned fixes and recovered residence locations")
  points(clean$x,clean$y,pch=16,cex=.33,col="#18282b55")
  points(p$x,p$y,col=colour[seq_len(nrow(p)) %% 3+1],pch=1,cex=2.7,lwd=2)
  points(centres$x,centres$y,pch=4,cex=1.4,lwd=2)
  legend("topleft",c("Smoothed track","Recovered centroid","Known centroid"),lty=c(1,NA,NA),
         pch=c(NA,1,4),col=c("#708897","#03847e","#171717"),bty="n")
  dev.off()
  s <- read("sweep.csv")
  device("sensitivity.png")
  par(mfrow=c(1,2),mar=c(4,4,4,2))
  for (name in c("patches","centroid_rmse_m")) {
    z <- matrix(s[[name]],nrow=3)
    palette <- hcl.colors(24,"Teal")
    image(1:3,1:3,z,axes=FALSE,col=palette,useRaster=TRUE,xlab="Spatial buffer (m)",ylab="Maximum speed (m/s)",
          main=if(name=="patches") "Recovered patches" else "Centroid RMSE (m)")
    axis(1,1:3,c(25,50,100)); axis(2,1:3,c(10,20,35))
    text(rep(1:3,3),rep(1:3,each=3),ifelse(is.na(z),"n/a",sprintf("%.2f",z)),cex=1.1)
  }
  dev.off()
  n <- read("control.csv")
  speed <- atl_get_speed(n)
  device("control.png")
  plot(speed$time-epoch,speed$speed_in,type="l",ylim=c(0,10),lwd=2,col="#365db7",
       xlab="Seconds",ylab="Incoming speed (m/s)",main="Uniform transit control: no residence patches")
  abline(h=3,lty=2,col="#ad5248",lwd=2)
  legend("right",c("Control speed","Residence limit"),lty=c(1,2),col=c("#365db7","#ad5248"),bty="n")
  dev.off()
}
action <- commandArgs(trailingOnly=TRUE)[1]
get(action)()
