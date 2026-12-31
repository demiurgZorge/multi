"""Read highlighted keys on a stationary Synthesia-style keyboard."""
import argparse, csv, json, colorsys
from pathlib import Path
import av
import numpy as np
from PIL import Image

NAMES='C C# D D# E F F# G G# A A# B'.split()
WHITE=[0,2,4,5,7,9,11]
BLACK={1:.42,3:1.58,6:3.33,8:4.5,10:5.67}
def name(n):
    return NAMES[n%12]+str(n//12-1)

def palette(h):
    for edge,label in [(15,'red'),(44,'orange'),(69,'yellow'),(155,'green'),
                       (198,'cyan'),(252,'blue'),(316,'purple'),(345,'pink'),(361,'red')]:
        if h<edge: return label

def sample_layout(size):
    w,h=size
    return [1114.5*w/1797,1396.5*w/1797,752*h/806,634*h/806]

def points(size,layout):
    w,h=size
    x0,x1,yw,yb=layout
    dx=(x1-x0)/7
    if dx<5 or not 0<yb<yw<h: raise ValueError('Проверь позиции C4, C5 и высоту чёрных клавиш')
    result=[]
    for n in range(128):
        octv,k=divmod(n-60,12)
        black=k in BLACK
        offset=BLACK[k] if black else WHITE.index(k)
        x=round(x0+(7*octv+offset)*dx)
        y=round(yb if black else yw)
        if .23*dx<=x<w-.23*dx:
            result.append((n,x,y))
    return result,dx

def sampler(size,layout):
    keys,dx=points(size,layout)
    a=np.array(keys)
    w,h=size
    xx=np.clip(a[:,1,None]+np.rint(np.linspace(-.13,.13,5)*dx).astype(int),0,w-1)
    yy=np.clip(a[:,2,None]+np.rint(np.linspace(-.27,.27,7)*dx).astype(int),0,h-1)
    def read(rgb):
        pixels=rgb[yy[:,:,None],xx[:,None,:]].reshape(len(a),35,3)
        med=np.partition(pixels,17,axis=1)[:,17,:]
        active={}
        for i in np.flatnonzero((np.ptp(med,axis=1)>=40)&(med.max(axis=1)>=85)):
            r,g,b=med[i].tolist()
            hue,sat,_=colorsys.rgb_to_hsv(r,g,b)
            if sat>=.24:
                active[keys[i][0]]=(palette(hue*360),'#%02x%02x%02x'%(r,g,b))
        return active
    return read

def calibrate(im):
    import tkinter as tk
    from PIL import ImageTk
    root=tk.Tk()
    root.title('Piano • калибровка')
    w,h=im.size
    scale=min((root.winfo_screenwidth()-80)/w,(root.winfo_screenheight()-180)/h,1.5)
    shown=im.resize((round(w*scale),round(h*scale)))
    pic=ImageTk.PhotoImage(shown)
    msg=tk.Label(root,font=('Arial',12))
    msg.pack()
    cv=tk.Canvas(root,width=pic.width(),height=pic.height(),highlightthickness=0)
    cv.pack()
    clicks=[]
    result=[]
    tips=['1. Щёлкни по центру нижней части белой C4, ниже чёрных клавиш',
          '2. Так же отметь C5, на октаву правее',
          '3. Щёлкни в середине любой чёрной клавиши по высоте',
          'Проверь точки на обоих краях. Enter — принять, правый клик — заново']
    def redraw(event=None):
        if event: clicks.clear()
        cv.delete('all')
        cv.create_image(0,0,image=pic,anchor='nw')
        msg.config(text=tips[len(clicks)])
        for x,y in clicks: cv.create_oval(x-3,y-3,x+3,y+3,fill='red')
        result.clear()
        if len(clicks)==3:
            layout=[v/scale for v in (clicks[0][0],clicks[1][0],clicks[0][1],clicks[2][1])]
            try: keys,_=points(im.size,layout)
            except ValueError as e:
                msg.config(text=str(e)+' • правый клик — сброс')
                return
            result.extend(layout)
            for n,x,y in keys:
                x*=scale
                y*=scale
                cv.create_oval(x-3,y-3,x+3,y+3,fill='cyan',outline='black')
                if n%12==0: cv.create_text(x,y-12,text=name(n),fill='red')
    def click(e):
        if len(clicks)<3:
            clicks.append((e.x,e.y))
            redraw()
    cv.bind('<Button-1>',click)
    cv.bind('<Button-3>',redraw)
    root.bind('<Return>',lambda e:root.destroy() if result else None)
    root.protocol('WM_DELETE_WINDOW',lambda:(result.clear(),root.destroy()))
    redraw()
    root.mainloop()
    if not result: raise SystemExit('Отменено')
    return result

def preview(path,seconds):
    with av.open(str(path)) as c:
        s=c.streams.video[0]
        if seconds: c.seek((s.start_time or 0)+int(seconds/s.time_base),stream=s)
        for f in c.decode(s):
            if not seconds or f.time is None or f.time>=seconds+float((s.start_time or 0)*s.time_base):
                return f.to_image()
    raise ValueError('Нет кадра для калибровки. Уменьши --at')

def process(path,layout,size):
    out=path.with_name(path.name+'.keys')
    out.mkdir(exist_ok=True)
    read=sampler(size,layout)
    (out/'layout.json').write_text(json.dumps(dict(size=size,layout=layout)),encoding='utf8')
    held={}
    with av.open(str(path)) as c, (out/'frames.jsonl').open('w',encoding='utf8') as frames, (out/'notes.csv').open('w',newline='',encoding='utf-8-sig') as notes:
        writer=csv.writer(notes)
        writer.writerow(['start_ms','end_ms','duration_ms','voice','note','midi'])
        def update(now,current):
            for n,(start,voice) in list(held.items()):
                if n not in current or current[n][0]!=voice:
                    writer.writerow([start,now,now-start,voice,name(n),n])
                    del held[n]
            for n,(voice,_) in current.items():
                held.setdefault(n,(now,voice))
        stream=c.streams.video[0]
        stream.thread_type='AUTO'
        first=previous=None
        step=1000/float(stream.average_rate) if stream.average_rate else None
        for i,f in enumerate(c.decode(stream)):
            if (f.width,f.height)!=size: raise ValueError('Размер кадра изменился')
            if f.pts is None: raise ValueError('Отсутствует временная метка кадра')
            t=f.pts*f.time_base
            if first is None: first=t
            if previous is not None:
                if t<previous: raise ValueError('Нарушен порядок меток времени')
                if t>previous: step=float((t-previous)*1000)
            previous=t
            ms=round((t-first)*1000)
            current=read(f.to_ndarray(format='rgb24'))
            update(ms,current)
            data=[dict(note=name(n),midi=n,voice=v,rgb=color) for n,(v,color) in current.items()]
            frames.write(json.dumps(dict(frame=i,time_ms=ms,keys=data),separators=(',',':'))+'\n')
            if i%500==0: print(path.name,i,'frames',ms,'ms',flush=True)
        if first is None: raise ValueError('Нет видеокадров')
        duration=getattr(f,'duration',0)
        tail=float(duration*f.time_base*1000) if duration else step
        if not tail: raise ValueError('Нет длительности последнего кадра')
        update(round((previous-first)*1000+tail),{})
    print(out,i+1,'frames')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('videos',nargs='*',type=Path)
    p.add_argument('--at',type=float,default=0,help='preview time in seconds')
    group=p.add_mutually_exclusive_group()
    group.add_argument('--sample',action='store_true')
    group.add_argument('--layout',type=Path)
    args=p.parse_args()
    if not args.videos:
        from tkinter import Tk,filedialog
        root=Tk()
        root.withdraw()
        args.videos=list(map(Path,filedialog.askopenfilenames(title='Выбери видео с одинаковой клавиатурой')))
        root.destroy()
        if not args.videos: return
    im=preview(args.videos[0],args.at)
    if args.layout:
        cfg=json.loads(args.layout.read_text(encoding='utf8'))
        if tuple(cfg['size'])!=im.size: p.error('Размер видео отличается от калибровки')
        layout=cfg['layout']
    elif args.sample: layout=sample_layout(im.size)
    else: layout=calibrate(im)
    for path in args.videos: process(path,layout,im.size)
if __name__=='__main__': main()
