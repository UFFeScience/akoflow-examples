import fs from "node:fs";
import path from "node:path";
import {
  Vector3, Ellipse, Ellipsoid, Cylinder, Hyperboloid, Plane, Superellipse,
  EllipticParaboloid, Superellipsoid, Line, ProximityQuery2D as P2,
  ProximityQuery3D as P3, ShortestDistance2D as S2, ShortestDistance3D as S3
} from "/opt/nongon/dist/index.js";

const out="outputs";
fs.mkdirSync(out,{recursive:true});
const root="https://raw.githubusercontent.com/NON-GON/Testing-Dataset/0cc5e07007ba91ec3fa5aedbef63c8a3331ae60b";
const groups={
  PQ:{EllipseEllipse:.9965,CylinderCylinder:.9685,EllipsoidEllipsoid:.9975},
  SD:{PointEllipse:.007352,SuperellipseLineSegment:.010067,EllipseEllipse:.139106},
  "edge/PQ":{EllipseEllipse:30,EllipsoidEllipsoid:30,CylinderCylinder:30,EllipsoidEllipticParaboloid:29,HyperboloidPlane:23},
  "edge/SD":{EllipseEllipse:null,PointEllipse:null,SuperEllipsoidPlane:null}
};
function dump(name,data){fs.writeFileSync(path.join(out,name),JSON.stringify(data,null,2)+"\n")}
function vec(r,p,x,y,z){return new Vector3(r[p+x]??0,r[p+y]??0,r[p+z]??0)}
const center=(r,p)=>vec(r,p,"cx","cy","cz"), rot=(r,p)=>vec(r,p,"rx","ry","rz");
const ellipse=(r,p)=>new Ellipse(center(r,p),r[p+"xr"],r[p+"yr"],rot(r,p),24);
const ellipsoid=(r,p)=>new Ellipsoid(center(r,p),r[p+"xr"],r[p+"yr"],r[p+"zr"],rot(r,p),16);
const cylinder=(r,p)=>new Cylinder(center(r,p),r[p+"r"],r[p+"r"],r[p+"h"],rot(r,p),16);
const plane=r=>new Plane(center(r,"p_"),rot(r,"p_"),16);
const query={
  PQ:{
    EllipseEllipse:r=>P2.Ellipse_Ellipse_Caravantes(ellipse(r,"a_"),ellipse(r,"b_")),
    EllipsoidEllipsoid:r=>P3.Ellipsoid_Ellipsoid_Caravantes(ellipsoid(r,"a_"),ellipsoid(r,"b_")),
    CylinderCylinder:r=>P3.Cylinder_Cylinder_Chittawadigi(cylinder(r,"a_"),cylinder(r,"b_")),
    EllipsoidEllipticParaboloid:r=>P3.Ellipsoid_EllipticParaboloid_Brozos(ellipsoid(r,"e_"),
        new EllipticParaboloid(center(r,"p_"),r.p_ax,r.p_by,r.p_h,rot(r,"p_"),16)),
    HyperboloidPlane:r=>P3.Hyperboloid_Plane(new Hyperboloid(center(r,"h_"),r.h_ax,r.h_by,r.h_c,2*r.h_zlim,rot(r,"h_"),"one-sheeted",16),plane(r))
  },
  SD:{
    PointEllipse:r=>S2.pointEllipseObj(vec(r,"p_","x","y","z"),ellipse(r,"e_")),
    EllipseEllipse:r=>S2.ellipseEllipse(ellipse(r,"a_"),ellipse(r,"b_")),
    SuperellipseLineSegment:r=>S2.superellipseLine(new Line(vec(r,"l_","sx","sy","sz"),vec(r,"l_","ex","ey","ez"),rot(r,"l_")),
         new Superellipse(center(r,"se_"),r.se_xr,r.se_yr,r.se_exp,rot(r,"se_"),24)),
    SuperEllipsoidPlane:r=>S3.superellipsoidPlane(plane(r),
      new Superellipsoid(center(r,"se_"),r.se_xr,r.se_yr,r.se_zr,r.se_e1,r.se_e2,rot(r,"se_"),16))
  }
};
const oldLog=console.log;
let trace=0;
console.log=()=>{ if(++trace>4096) throw new Error("Upstream iteration guard"); }; // Upstream distance routines print per-iteration diagnostics.
function parse(text){
  const [header,...rows]=text.trim().split(/\r?\n/);
  const cols=header.split(",");
  return rows.map(line=>Object.fromEntries(line.split(",").map((val,i)=>[cols[i],val===""?NaN:Number(val)])));
}
async function download(key,name){
  const res=await fetch(`${root}/${key}/${name}.csv`,{signal:AbortSignal.timeout(30000)});
  if(!res.ok) throw new Error(`Dataset ${key}/${name} HTTP ${res.status}`);
  return parse(await res.text());
}
function distPair(p){return p[0].distanceTo(p[1])}
function summarize(key,name,rows){
  const type=key.split("/").at(-1), fn=query[type][name];
  let pass=0, nonfinite=0, error=0, sepError=0, sepN=0, sepBad=0, overlapBad=0, disagreements=0;
  for(const row of rows){
    trace=0;
    let q;
    try {q=fn(row);} catch { nonfinite++; continue; }
    if(type==="PQ"){
      const value=Number(q);
      pass+=Number(value===row.collision);
      disagreements+=Number(value!==row.nongon_result);
    }else{
      const d=distPair(q), target=row.signed_distance;
      if(!Number.isFinite(d)){nonfinite++;continue}
      const e=d-target;
      error+=e*e;
      if(Math.abs(e)<=.001) pass++;
      else if(target>0) sepBad++;
      else if(target<0) overlapBad++;
      if(target>0){sepN++;sepError+=e*e}
    }
  }
  return {group:key,pair:name,rows:rows.length,pass,nonfinite,
          accuracy:type==="PQ"?pass/rows.length:null,reference:groups[key][name],
          rmse:type==="SD"&&rows.length>nonfinite?Math.sqrt(error/(rows.length-nonfinite)):null,
          separatedRmse:sepN?Math.sqrt(sepError/sepN):null,sepBad,overlapBad,disagreements};
}
async function run(keys){
  const rows=[];
  for(const key of keys)
    for(const name of Object.keys(groups[key])){
      const data=await download(key,name);
      rows.push(summarize(key,name,data));
    }
  return rows;
}
function nullControl(){
  let seed=42;
  function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
  const metrics={ellipses:{falsePositive:0,invalid:0,min:Infinity},ellipsoids:{falsePositive:0},cylinders:{falsePositive:0},points:{invalid:0,min:Infinity}};
  for(let i=0;i<500;i++){
    const z=20+20*random(), r={a_xr:1+random(),a_yr:1+random(),b_xr:1+random(),b_yr:1+random(),
        a_zr:1+random(),b_zr:1+random(),a_r:1+random(),b_r:1+random(),a_h:2,b_h:2,b_cx:z,
        p_x:z,e_xr:1+random(),e_yr:1+random(),a_rz:360*random(),b_rz:360*random()};
    trace=0;
    metrics.ellipses.falsePositive+=Number(query.PQ.EllipseEllipse(r));
    metrics.ellipsoids.falsePositive+=Number(query.PQ.EllipsoidEllipsoid(r));
    metrics.cylinders.falsePositive+=Number(query.PQ.CylinderCylinder(r));
    for(const [name,pair] of [["ellipses","EllipseEllipse"],["points","PointEllipse"]]){
      let d; trace=0;
      try { d=distPair(query.SD[pair](r)); } catch { d=NaN; }
      if(!Number.isFinite(d)||d<=0) metrics[name].invalid++;
      else metrics[name].min=Math.min(metrics[name].min,d);
    }
  }
  return metrics;
}
const phase=process.argv[2];
if(phase==="prepare") dump("benchmark.json",{library:"e5f2cf4834436e95cf266ea2cd7063cf5556efd9",root,groups,nullRowsPerFamily:500,seed:42});
if(phase==="baseline") dump("baseline.json",await run(["PQ","SD"]));
if(phase==="edges") dump("edges.json",await run(["edge/PQ","edge/SD"]));
if(phase==="null") dump("null.json",nullControl());
oldLog(`Finished ${phase}`);
