import json,subprocess as sp,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
def ff(*args):sp.run(['ffmpeg','-y','-loglevel','error',*map(str,args)],check=True)
def stamp(f):
 ms=round(f*1000/16)
 return '00:%02d:%02d,%03d'%(ms//60000,ms//1000%60,ms%1000)
d=json.loads(Path("ending.json").read_text(encoding='utf8'))
title=d['title_card_ru']
import shutil
font=next((x for x in [Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),Path(os.getenv('WINDIR','C:/Windows'))/'Fonts/arialbd.ttf',Path('title.ttf')] if x.is_file()),None)
if font is None: raise RuntimeError('Place Cyrillic bold font title.ttf beside make.py')
if font.name!='title.ttf': shutil.copyfile(font,'title.ttf')
inputs=[]
filters=[]
i=0
for sh in d['shots']:
 a,b=sh['in'],sh['out']
 inputs+=["-framerate","16","-i",sh['ref']]
 x,y,w,h=sh['crop']
 fx=f'crop={w}:{h}:{x}:{y},scale=1024:576:flags=lanczos,setsar=1,format=yuv420p,loop=loop={b-a-1}:size=1:start=0,trim=end_frame={b-a},settb=1/16,setpts=N'
 if i==0:fx+=',fade=in:s=0:n=5'
 if i==5:fx+=',fade=out:s=15:n=7'
 if i==6:fx+=',fade=in:s=0:n=5'
 if i==7:fx+=f",drawbox=x=0:y=450:w=iw:h=126:color=0x073239@0.93:t=fill:enable='gte(n,32)',drawtext=fontfile=title.ttf:text='{title}':fontsize=48:fontcolor=0xffedbb:x=(w-tw)/2:y=492:enable='gte(n,32)'"
 filters.append(f'[{i}:v]{fx}[v{i}]');i+=1
filters.append(''.join(f'[v{j}]' for j in range(i))+'concat=n=8:v=1:a=0[v]')
ff(*inputs,'-filter_complex',';'.join(filters),'-map','[v]','-c:v','libx264','-preset','veryfast','-crf',15,'-r',16,'tail.mp4')
for intro in (24,84):
 lines=Path('original.srt').read_text(encoding='utf8').strip().split('\n\n') if intro==84 else []
 for s in d['shots']:
  if not s.get('line_ru'):continue
  lines.append(f"{len(lines)+1}\n{stamp(intro*16+s['in']+4)} --> {stamp(intro*16+s['out']-3)}\n{s['line_ru']}")
 name='Spirit_'+str(intro+20)+'s'
 Path(name+'.srt').write_text('\n\n'.join(lines)+'\n',encoding='utf8')
 fg=f"[0:v]trim=end_frame={intro*16},setpts=PTS-STARTPTS,scale=1024:576,setsar=1[v0];[v0][1:v]concat=n=2:v=1:a=0,subtitles={name}.srt:force_style='FontName=DejaVu Sans,FontSize=16,MarginV=15,Outline=1,Shadow=0'[v]"
 ff('-i','Spirit_84s.mp4','-i','tail.mp4','-filter_complex',fg,'-map','[v]','-c:v','libx264','-preset','veryfast','-crf',16,'-pix_fmt','yuv420p','-r',16,'-movflags','+faststart',name+'.mp4')
