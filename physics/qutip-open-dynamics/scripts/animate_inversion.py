"""Render a small GIF from an AkôFlow Jaynes–Cummings CSV (requires Pillow)."""
import csv
import sys
from PIL import Image, ImageDraw

with open(sys.argv[1], newline="") as f:
    samples = [(float(row["time"]), float(row["inversion"])) for row in csv.DictReader(f)]
width, height = 720, 300
left, right, top, bottom = 56, width - 30, 54, height - 46
def pixel(t, z):
    return round(left + t/25 * (right-left)), round(top + (1-z)/2 * (bottom-top))
points = [pixel(t,z) for t,z in samples]
base = Image.new("RGB", (width,height), "#f8fafc")
draw = ImageDraw.Draw(base)
draw.rectangle([pixel(2.5,1),pixel(4.5,-1)], fill="#e5e7eb")
draw.rectangle([pixel(5,1),pixel(9,-1)], fill="#dbeafe")
for z in (-1,0,1):
    a,b=pixel(0,z),pixel(25,z)
    draw.line([a,b], fill="#a7b3c2")
    draw.text((18,a[1]-5),f"{z:+d}",fill="#17243b")
for t in (0,5,10,15,20,25):
    x,y=pixel(t,-1)
    draw.line([(x,y),(x,y+5)],fill="#738399")
    draw.text((x-5,y+8),str(t),fill="#17243b")
draw.text((left,14),"Atomic inversion   /   Jaynes-Cummings model",fill="#17243b")
draw.text((left,31),"Gray: proposed collapse window   Blue: proposed revival window",fill="#344565")
draw.text((width//2-14,height-18),"Time",fill="#17243b")
draw.line(points,fill="#9cb0cb",width=1)
frames=[]
indices=list(range(0,len(samples),5))
if indices[-1]!=len(samples)-1:indices.append(len(samples)-1)
for idx in indices:
    frame=base.copy()
    d=ImageDraw.Draw(frame)
    if idx: d.line(points[:idx+1],fill="#164e8b",width=2)
    x,y=points[idx]
    d.ellipse((x-4,y-4,x+4,y+4),fill="#b9470b")
    d.text((right-65,14),f"t = {samples[idx][0]:.2f}",fill="#17243b")
    frames.append(frame)
frames[0].save(sys.argv[2],save_all=True,append_images=frames[1:],
               duration=[65]*(len(frames)-1)+[750],loop=0,optimize=True)
