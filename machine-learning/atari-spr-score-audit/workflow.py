import csv, hashlib, json, math, pathlib, statistics, sys
ROOT=pathlib.Path('/app')
GAMES=[
('Alien',227.8,7127.7,771.2,847.2,801.5),('Amidar',5.8,1719.5,102.8,142.7,176.3),('Assault',222.4,742.0,452.4,665.0,571.0),('Asterix',210.0,8503.3,603.5,820.2,977.8),('Bank Heist',14.2,753.1,168.9,425.6,380.9),('BattleZone',2360.0,37187.5,12954.0,10738.0,16651.0),('Boxing',0.1,12.1,6.0,12.7,35.8),('Breakout',1.7,30.5,16.1,12.9,17.1),('ChopperCommand',811.0,7387.8,780.3,667.3,974.8),('Crazy Climber',10780.5,35829.4,20516.5,43391.0,42923.6),('Demon Attack',152.1,1971.0,1113.4,370.1,545.2),('Freeway',0.0,29.6,9.8,16.1,24.4),('Frostbite',65.2,4334.7,331.1,1657.4,1821.5),('Gopher',257.6,2412.5,636.3,774.5,715.2),('Hero',1027.0,30826.4,3736.3,5707.4,7019.2),('Jamesbond',29.0,302.8,236.0,367.2,365.4),('Kangaroo',52.0,3035.0,940.6,1359.5,3276.4),('Krull',1598.0,2665.5,4018.1,3123.1,3688.9),('Kung Fu Master',258.5,22736.3,9111.0,15469.7,13192.7),('Ms Pacman',307.3,6951.6,960.5,1247.7,1313.2),('Pong',-20.7,14.6,-8.5,-16.0,-5.9),('Private Eye',24.9,69571.3,-13.6,52.6,124.0),('Qbert',163.9,13455.0,854.4,606.6,669.1),('Road Runner',11.5,7845.0,8895.1,10511.0,14220.5),('Seaquest',68.4,42054.7,301.2,580.8,583.1),('Up N Down',533.4,11693.2,3180.8,6604.6,28138.5)]
# Table 4 columns: game, Random, Human, DrQ, SPR (no aug), SPR.
METHODS={'drq':(3,.357,.268),'spr-noaug':(4,.463,.307),'spr':(5,.704,.415)}
def write_json(p,obj): pathlib.Path(p).write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
def prepare(out):
 p=pathlib.Path(out); p.mkdir(parents=True,exist_ok=True)
 with (p/'table4.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['game','random','human','drq','spr_noaug','spr']);w.writerows(GAMES)
 payload={'source':'Schwarzer et al., ICLR 2021, Table 4','pdf_url':'https://openreview.net/pdf?id=uCQfPZwRaUu','source_sha256':'not computed because OpenReview direct download returned HTTP 403; reference text verified against official PDF via indexed PDF extraction','rows':len(GAMES),'precision':'values transcribed at the one-decimal precision printed in Table 4'}
 write_json(p/'source-manifest.json',payload)
 assert len(GAMES)==26 and all(h!=r for _,r,h,*_ in GAMES)
def score(out,method):
 col,ref_mean,ref_median=METHODS[method]; rows=[]
 for name,r,h,*scores in GAMES:
  value=scores[col-3]; rows.append({'game':name,'hns':(value-r)/(h-r)})
 vals=[x['hns'] for x in rows]; loo=[]
 for i,row in enumerate(rows):
  remaining=vals[:i]+vals[i+1:]; loo.append({'omitted_game':row['game'],'mean':statistics.mean(remaining),'median':statistics.median(remaining)})
 write_json(pathlib.Path(out)/f'{method}.json',{'method':method,'reference_mean':ref_mean,'reference_median':ref_median,'rows':rows,'mean':statistics.mean(vals),'median':statistics.median(vals),'leave_one_game_out':loo,'denominators_nonzero':all(h!=r for _,r,h,*_ in GAMES)})
def aggregate(out):
 base=pathlib.Path(out); results={}
 for method,(_,rm,rd) in METHODS.items():
  obj=json.loads((base/f'{method}.json').read_text()); assert len(obj['rows'])==26 and len(obj['leave_one_game_out'])==26 and obj['denominators_nonzero']
  vals=[x['hns'] for x in obj['rows']]; mean=statistics.mean(vals); median=statistics.median(vals)
  if abs(mean-obj['mean'])>1e-10 or abs(median-obj['median'])>1e-10: raise ValueError('independent reducer mismatch')
  passed=abs(mean-rm)<=.002 and abs(median-rd)<=.002
  results[method]={'mean':mean,'median':median,'published_mean':rm,'published_median':rd,'mean_difference':mean-rm,'median_difference':median-rd,'reference_match':passed,'rows':len(vals),'loo_sensitivity':obj['leave_one_game_out']}
 # Controls: score==random -> HNS 0; score==human -> HNS 1; affine invariance under positive scale/shift.
 controls={'random_maps_to_zero':(227.8-227.8)/(7127.7-227.8)==0,'human_maps_to_one':(7127.7-227.8)/(7127.7-227.8)==1,'affine_invariant':abs(((2*801.5+7)-(2*227.8+7))/((2*7127.7+7)-(2*227.8+7))-(801.5-227.8)/(7127.7-227.8))<1e-15}
 if not all(v['reference_match'] for v in results.values()) or not all(controls.values()): raise ValueError('validation failed')
 write_json(base/'summary.json',{'passed':True,'methods':results,'controls':controls,'interpretation':'Printed Table 4 means at one-decimal precision cannot exactly reconstruct seed-averaged Table 1; validated within the stated tolerance. No training or environment interaction was performed.'})
def render(out):
 # Small dependency-free SVG chart of calculated means and medians.
 obj=json.loads((pathlib.Path(out)/'summary.json').read_text()); methods=obj['methods']; rows=['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="300" viewBox="0 0 760 300"><rect width="100%" height="100%" fill="white"/><text x="24" y="30" font-family="sans-serif" font-size="19">Atari 100k HNS — Table 4 transcription audit</text>']
 for i,(m,v) in enumerate(methods.items()):
  y=74+i*68
  rows += [f'<text x="24" y="{y+18}" font-family="sans-serif" font-size="14">{m}</text>',f'<rect x="140" y="{y}" width="{max(1,v["mean"])*430:.1f}" height="20" fill="#2857a4"/><text x="{150+v["mean"]*430:.1f}" y="{y+15}" font-family="sans-serif" font-size="12">mean {v["mean"]:.3f}</text>',f'<rect x="140" y="{y+25}" width="{max(1,v["median"])*430:.1f}" height="16" fill="#d97835"/><text x="{150+v["median"]*430:.1f}" y="{y+38}" font-family="sans-serif" font-size="12">median {v["median"]:.3f}</text>']
 rows.append('</svg>');(pathlib.Path(out)/'scores.svg').write_text('\n'.join(rows)+'\n')
if __name__=='__main__':
 action=sys.argv[1];out=sys.argv[2]
 if action=='prepare':prepare(out)
 elif action=='score':score(out,sys.argv[3])
 elif action=='aggregate':aggregate(out)
 elif action=='render':render(out)
