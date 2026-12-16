"""Daily VIP video, owner's approved style (16 Dec 2026): one slow, constant-speed scroll from start to end,
no stops, no jerks. Makes the YouTube file (house track) and the TikTok file (owner's sound) from the same frames.

usage: vip_scroll.py posts.json "16 Dec 2026" youtube.mp4 tiktok.mp4 [--sl N] [--info]
posts.json is the same as for vip_daily.py; a post may carry "kind" (sig/tp/sl/run/upd) to correct its label.
--sl N sets the SL count when the posts show more SL hits than there are separate SL posts. --info prints counts only.
--music nice|phonk|trap|house picks the YouTube track (default house = owner's choice, 16 Dec 2026;
phonk/trap/house from viralmusic.py, nice = nicemusic.py).
"""
import sys,json,subprocess,re,os,tempfile
import numpy as np
from PIL import Image
T=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,T)
import vip_daily as v
import nicemusic, viralmusic
def kind(p):
    t=p.get('txt') or ''
    if not p.get('kind'):
        if re.search(r'hit\s*stop\s*loss',t,re.I): return 'sl'
        if re.search(r'tp\s*\d.*hit',t,re.I) and not re.search(r'(sl|stop\s*loss)\s*hit',t,re.I): return 'tp'
    return v.kind(p)
posts=json.load(open(sys.argv[1])); label=sys.argv[2]; out_yt,out_tt=sys.argv[3:5]
W,H=v.W,v.H; FPS=60; PX=4   # whole pixels per frame => perfectly even motion
MAXDUR=176   # YouTube Shorts limit is 180 s: on very long days scroll one pixel per frame faster
by={}
for p in sorted(posts,key=lambda p:p['ts']):
    p['ts0']=by[p['msg_id']]['ts0'] if p['msg_id'] in by else p['ts']; by[p['msg_id']]=p
posts=sorted(by.values(),key=lambda p:(p['ts0'],p['msg_id']))
for p in posts: p['ts']=p['ts0']; p['kind']=kind(p)
cnt={k:sum(p['kind']==k for p in posts) for k in('sig','tp','sl','run')}; 
if '--sl' in sys.argv: cnt['sl']=int(sys.argv[sys.argv.index('--sl')+1])
res=[]
for p in posts:
    if p['kind']=='sig': continue
    if p['kind'] in('upd','photo') and not re.search(r"(pips?|tp|sl|profit|loss|hit|close|running|delete|cancel|\$|usd)",p['txt'] or '',re.I): continue
    ls=[x.strip() for x in p['txt'].split('\n') if x.strip()]
    b=[x for x in ls if re.search(r"(hit|running|pips?|delete|cancel|sl|profit)",x,re.I)]
    res.append((p['kind'],(b or ls or ['Result screenshot'])[0]))
HB=280
hd=Image.new('RGBA',(W,H),v.BG+(255,)); v.header(hd,label,cnt); hd=np.asarray(hd.convert('RGB'))[:HB]
bubs=[v.make_bubble(p) for p in posts]; GAP=30; ev=[]
feed=sum(b.height+GAP for b in bubs)
F0=H; P0=F0+HB+30; S0=P0+feed+40; E0=S0+H; TOT=E0+H
strip=Image.new('RGB',(W,TOT),v.BG)
strip.paste(v.intro_frame(3,label).convert('RGB'),(0,0))
y=P0
from PIL import ImageDraw
d=ImageDraw.Draw(strip)
for p,b in zip(posts,bubs):
    x=(W-v.BW)//2
    ev.append((p['kind'],y))
    c={'tp':v.GREEN,'sl':v.RED,'run':v.GOLD}.get(p['kind'])
    strip.paste(b,(x,y),b)
    if c: d.rounded_rectangle([x-5,y-5,x+b.width+4,y+b.height+4],34,outline=c,width=4)
    y+=b.height+GAP
strip.paste(v.summary_frame(5,label,cnt,res,None).convert('RGB'),(0,S0))
strip.paste(v.end_frame(0).convert('RGB'),(0,E0))
A=np.asarray(strip); 
while (TOT-H)/PX/FPS>MAXDUR: PX+=1
n=(TOT-H)//PX+1; dur=n/FPS
at=lambda k:[round((yy-0.62*H)/PX/FPS,2) for kk,yy in ev if kk==k]   # when that post scrolls into view
music=sys.argv[sys.argv.index('--music')+1] if '--music' in sys.argv else 'house'
print(json.dumps(dict(posts=len(posts),counts=cnt,height=TOT,duration=round(dur,1),tp_at=at('tp'),sl_at=at('sl'))))
if '--info' in sys.argv: sys.exit()
silent=os.path.join(tempfile.mkdtemp(prefix='vips_'),'v.mp4')
pr=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
 '-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',silent],stdin=subprocess.PIPE)
for i in range(n):
    o=i*PX; f=A[o:o+H].copy()
    # sticky header: arrives with the posts, stays at the top, leaves with the summary
    hy=min(max(0,F0-o),S0-HB-o)
    if hy<H and hy+HB>0:
        a=max(0,hy); e=min(H,hy+HB); f[a:e]=hd[a-hy:e-hy]
    pr.stdin.write(f.tobytes())
pr.stdin.close()
if pr.wait(): sys.exit('ffmpeg failed')
wav=silent[:-5]+'m.wav'
if music=='nice': nicemusic.make(dur,wav,chimes=[],whooshes=[])
else: viralmusic.make(dur,wav,music,cash=at('tp'),hits=at('sl'))
for out,audio in ((out_yt,['-i',wav]),(out_tt,['-stream_loop','-1','-i',T+'/sound/tiktok_sound.m4a'])):
    lv='loudnorm=I=-14:TP=-1.5,aresample=44100,' if out==out_yt else ''
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',silent,*audio,
     '-filter_complex',f'[1:a]{lv}atrim=0:{dur:.3f},afade=t=out:st={dur-1.5:.3f}:d=1.5[a]','-map','0:v','-map','[a]','-c:v','copy',
     '-c:a','aac','-b:a','192k','-t',f'{dur:.3f}','-movflags','+faststart',out],check=True)
    print(out)
