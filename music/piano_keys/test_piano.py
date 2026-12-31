from piano import *
from PIL import ImageDraw
from fractions import Fraction
from tempfile import TemporaryDirectory

def test():
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'test.mp4'
        size=(900,404)
        layout=sample_layout(size)
        xy={n:(x,y) for n,x,y in points(size,layout)[0]}
        with av.open(str(path),'w') as c:
            s=c.add_stream('libx264',rate=25)
            s.codec_context.width,s.codec_context.height=size
            s.codec_context.pix_fmt='yuv420p'
            s.codec_context.time_base=Fraction(1,1000)
            for ms,keys in [(0,{}),(40,{60:'orange',61:'yellow'}),(112,{60:'green'}),(160,{})]:
                im=Image.new('RGB',size,'gray')
                draw=ImageDraw.Draw(im)
                for n,color in keys.items():
                    x,y=xy[n]
                    draw.rectangle((x-5,y-10,x+5,y+10),fill=color)
                f=av.VideoFrame.from_image(im)
                f.pts=ms
                f.time_base=Fraction(1,1000)
                for packet in s.encode(f): c.mux(packet)
            for packet in s.encode(): c.mux(packet)
        process(path,layout,preview(path,0).size)
        d=path.with_name('test.mp4.keys')
        rows=[json.loads(line) for line in (d/'frames.jsonl').read_text().splitlines()]
        assert [r['time_ms'] for r in rows]==[0,40,112,160]
        assert [len(r['keys']) for r in rows]==[0,2,1,0]
        notes=(d/'notes.csv').read_text(encoding='utf-8-sig').splitlines()
        assert notes[1:]==['40,112,72,orange,C4,60','40,112,72,yellow,C#4,61','112,160,48,green,C4,60'],notes
        print('OK')
if __name__=='__main__': test()
