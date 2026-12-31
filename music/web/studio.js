"use strict";
const $ = id => document.getElementById(id);
const voices = {melody:"Мелодия", triplets:"Триоли", bass:"Бас"};
const keys = "C C# D D# E F F# G G# A A# B".split(" ");
const nameOf = n => keys[n%12]+(Math.floor(n/12)-1);
const local = id => id.split("/")[1];
const BAR = 48;
let files, groups, id, original, variant, rows, pos = 0, selected = null, loop = false;
let edits = {}, undos = [], redos = [], busy = false, loading = false;
let ctx, buffers = [], sources = [], buses, mode = 1, epoch = 0, origin = 0;
let loopFrom = 0, currentBar = -1, frame, activeCells = [], rate;
const cache = new Map();
const length = () => variant.bars * BAR;
const bar = () => Math.min(variant.bars-1,Math.floor(pos/BAR));
const dirty = () => Object.keys(edits).length > 0;
const playing = () => sources.length > 0;
const tell = (s,error=false) => { $("msg").textContent=s; $("msg").classList.toggle("error",error); };
async function request(url, data) {
    const r = await fetch(url, data ? {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)} : {});
    if (!r.ok) throw Error((await r.json()).error || r.statusText);
    return (url==="/wav" || url==="/mp3") ? r.blob() : r.json();
}
async function catalog() {
    ({files, groups}=await request("/catalog"));
    $("choice").replaceChildren();
    for (const [key,title] of Object.entries(groups)) {
        const group=document.createElement("optgroup");
        group.label=title;
        for (const f of files.filter(f=>f.startsWith(key+"/"))) {
            group.append(new Option(title+" · "+local(f).toUpperCase(),f));
        }
        if (group.children.length) $("choice").append(group);
    }
}
async function get(key) {
    if (!cache.has(key)) cache.set(key,request("/score?id="+encodeURIComponent(key)));
    return cache.get(key);
}
function eventList(score,b) {
    return score.events.filter(e=>e[0]<(b+1)*BAR && e[1]>b*BAR);
}
function cell(score,b) {
    const order=(a,z)=>a[2]-z[2]||a[0]-z[0]||a[1]-z[1]||a[3]-z[3];
    const a=eventList(original,b).sort(order), v=eventList(score,b).sort(order);
    if (a.length!==v.length || a.some((e,i)=>e.slice(0,3).some((x,k)=>v[i][k]!==x))) return 3;
    const diffs=new Set(a.map((e,i)=>v[i][3]-e[3]));
    return diffs.size>1 ? 2 : diffs.has(0)||!diffs.size ? 0 : 1;
}
function cursor(parent) {
    const c=document.createElement("div"); c.className="cursor"; parent.append(c);
}
function axis(parent,n,skip,label) {
    const row=document.createElement("div"); row.className="axis";
    const ticks=Array.from({length:n},(_,i)=>"<span>"+(i%skip===0?i+1:"")+"</span>").join("");
    row.innerHTML="<span>"+label+"</span><div class='cells'>"+ticks+"</div>";
    row.lastChild.onclick = event => {
        const box = row.lastChild.getBoundingClientRect();
        const portion = (event.clientX-box.left)/box.width;
        seek(parent.id==="map" ? Math.floor(portion*n)*BAR : bar()*BAR+Math.floor(portion*BAR));
    };
    parent.append(row);
}
function map() {
    const el=$("map"); el.replaceChildren();
    axis(el,variant.bars,variant.bars>20?4:1,"Такт");
    for (const [key,score] of rows) {
        const row=document.createElement("div"), active=key===id;
        row.className="maprow"+(active?" active":"");
        row.innerHTML="<span>"+(active?"▶ ":"")+local(key).toUpperCase()+"</span><div class='cells'></div>";
        const track=row.lastChild;
        for (let b=0;b<score.bars;b++) {
            const tile=document.createElement("i");
            const state=cell(active?variant:score,b);
            tile.className="s"+state;
            tile.title=local(key).toUpperCase()+" · такт "+(b+1)+" · "+["совпадает","транспозиция","изменены интервалы","изменены голоса"][state];
            track.append(tile);
        }
        row.onclick=e=>{
            const rect=track.getBoundingClientRect();
            const dest=Math.max(0,Math.min(score.bars-1,Math.floor((e.clientX-rect.left)*score.bars/rect.width)))*BAR;
            if (active) seek(dest); else openScore(key,dest);
        };
        el.append(row);
    }
    cursor(el);
}
async function openScore(key, at=0, saved=false) {
    $("choice").value=id||key;
    if (loading || (busy&&!saved)) return;
    if (!saved && dirty() && !confirm("Открыть другую вариацию без сохранения правок?")) return;
    pause(); loading=true; $("choice").disabled=true;
    try {
        const target=await get(key), group=key.split("/")[0];
        const peers=files.filter(k=>k.startsWith(group+"/") &&
            (group!=="short" || local(k).length===local(key).length) &&
            (group!=="copies" || local(k).split("_")[0]===local(key).split("_")[0]));
        const keysToShow=group==="copies" ? [key,...peers.filter(k=>k!==key).reverse().slice(0,9)] : peers;
        rows=await Promise.all(keysToShow.map(async k=>[k,await get(k)]));
        id=key; variant=structuredClone(target);
        variant.events.forEach((e,i)=>{e.idx=i; e.base=e[3];});
        rate=60/(variant.bpm*12);
        pos=at; selected=null; edits={}; undos=[]; redos=[]; currentBar=-1;
        buffers=[]; $("choice").value=key;
        $("choiceText").textContent=$("choice").selectedOptions[0].textContent;
        map(); refresh(); tell("Готово · "+variant.bpm+" BPM");
    } finally {loading=false;$("choice").disabled=busy;}
}

// Mix both parts on a single clock. Samples use the same six partials as play.py.
const SR=44100;
const tones=new Map();
function tone(key,size) {
    const tag=key+"/"+size;
    if (tones.has(tag)) return tones.get(tag);
    const tail=Math.floor(.65*SR), data=new Float32Array(size+tail);
    const f=440*2**((key-69)/12);
    [1,.48,.22,.12,.065,.035].forEach((weight,i)=>{
        const h=i+1;
        if (h*f>=SR/2) return;
        const w=2*Math.PI*f*h/SR, damp=Math.exp(-(.48+.15*h+f/1600)/SR);
        const a=2*damp*Math.cos(w), b=damp*damp;
        let x=0,y=weight*Math.sin(w)*damp;
        for(let j=1;j<data.length;j++) {
            data[j]+=y;
            const z=a*y-b*x; x=y; y=z;
        }
    });
    for(let i=0;i<Math.min(size,SR*.005);i++) data[i]*=i/(SR*.005);
    for(let i=0;i<tail;i++) data[size+i]*=(1-i/(tail-1))**3;
    if(tones.size>420) tones.clear();
    tones.set(tag,data); return data;
}
function mix(score) {
    const samples=Math.round(length()*rate*SR);
    const buf=ctx.createBuffer(1,samples+Math.floor(.65*SR),SR);
    const out=buf.getChannelData(0);
    for (const [a,b,,k,v] of score.events) {
        if(a>=length()) continue;
        const off=Math.floor(a*rate*SR), t=tone(k,Math.round((Math.min(b,length())-a)*rate*SR));
        for(let j=0;j<t.length && off+j<out.length;j++) out[off+j]+=t[j]*v/127;
    }
    let peak=0;
    for(const s of out) peak=Math.max(peak,Math.abs(s));
    return {buf,peak};
}
function route() {
    document.querySelectorAll("[data-mode]").forEach(b=>b.classList.toggle("on",+b.dataset.mode===mode));
    if(!buses) return;
    const gains=[[1,1,0,0],[0,0,1,1],[1,0,0,1],[.5,.5,.5,.5]][mode];
    const scale=.87/Math.max(.01,...buffers.filter(Boolean).map(b=>b.peak));
    buses.forEach((g,i)=>g.gain.setTargetAtTime(gains[i]*scale,ctx.currentTime,.005));
}
function position() {
    if (!playing()) return pos;
    const t=origin+Math.max(0,ctx.currentTime-epoch)/rate;
    return loop ? loopFrom+(t-loopFrom)%BAR : Math.min(length(),t);
}
function pause() {
    cancelAnimationFrame(frame);
    if (!playing()) return;
    pos=position();
    sources.forEach(s=>{s.stop();s.disconnect();}); sources=[];
    $("play").textContent="▶ Играть"; refresh();
}
function enableAudio() {
    if(!ctx) {
        ctx=new AudioContext();
        const merger=ctx.createChannelMerger(2); merger.connect(ctx.destination);
        buses=Array.from({length:4},(_,i)=>{
            const g=ctx.createGain();g.gain.value=0;g.connect(merger,0,i%2);return g;
        });
    }
    ctx.resume();
}
let preview;
function audition(key) {
    enableAudio();
    if (preview) preview.stop();
    const data=tone(key,Math.round(SR*.22));
    const buf=ctx.createBuffer(1,data.length,SR);
    buf.copyToChannel(data,0);
    preview=ctx.createBufferSource();
    preview.buffer=buf;
    const gain=ctx.createGain();
    gain.gain.value=.19;
    preview.connect(gain);gain.connect(ctx.destination);preview.start();
}
function play() {
    if(!variant || loading || playing()) return;
    enableAudio();
    if(preview) preview.stop();
    if(pos>=length()) pos=0;
    buffers[0] ||= mix(original); buffers[1] ||= mix(variant);
    route(); origin=pos; loopFrom=bar()*BAR; epoch=ctx.currentTime+.025;
    sources=buffers.map(({buf},i)=>{
        const s=ctx.createBufferSource(); s.buffer=buf;
        s.connect(buses[i*2]);s.connect(buses[i*2+1]);
        s.loop=loop;s.loopStart=loopFrom*rate;s.loopEnd=(loopFrom+BAR)*rate;
        s.start(epoch,origin*rate);return s;
    });
    selected=null; currentBar=-1; $("play").textContent="Ⅱ Пауза";
    function tick() {
        pos=position(); refresh();
        if(!loop && ctx.currentTime>=epoch+buffers[0].buf.duration-origin*rate){pause();return;}
        frame=requestAnimationFrame(tick);
    }
    tick();
}
function seek(t) {
    if(!variant || loading) return;
    const resume=playing(); pause();
    pos=Math.min(length()-.001,Math.max(0,t)); selected=null; currentBar=-1; refresh();
    if(resume) play();
}
function same(e) {
    return original.events.find(o=>o[2]===e[2]&&o[0]===e[0]&&o[1]===e[1]&&o[3]===e[3]);
}
function equivalent(e) {
    const matches=n=>n[2]===e[2]&&n[0]===e[0]&&n[1]===e[1];
    const index=variant.events.filter(matches).indexOf(e);
    return original.events.filter(matches)[index];
}
function drawBar() {
    const parent=$("lanes"), b=bar(), start=b*BAR;
    parent.replaceChildren(); activeCells=[]; currentBar=b;
    $("now").textContent="Такт "+(b+1);
    axis(parent,12,1,"Позиция в триолях");
    for (const [ch,key] of variant.voices.entries()) {
        for(const [part,score] of [["orig",original],["var",variant]]) {
            const lane=document.createElement("div");
            lane.className="lane "+part;
            lane.innerHTML="<span>"+voices[key]+" · "+(part==="orig"?"Ориг.":local(id).toUpperCase())+"</span><div class='track'></div>";
            const track=lane.lastChild;
            const slots=[];
            for(const e of eventList(score,b).filter(e=>e[2]===ch).sort((a,z)=>a[0]-z[0]||z[3]-a[3])) {
                let slot=slots.findIndex(end=>end<=e[0]);
                if(slot===-1) slot=slots.length;
                slots[slot]=e[1];
                const l=Math.max(0,e[0]-start),r=Math.min(BAR,e[1]-start);
                const btn=document.createElement("button");
                btn.className="note"+(part==="var"&&!same(e)?" diff":"")+(e===selected?" pick":"");
                btn.textContent=nameOf(e[3]);
                btn.title=btn.textContent+" · MIDI "+e[3]+" · "+(e[1]-e[0])+"/48";
                btn.style.cssText="left:"+l/BAR*100+"%;width:"+(r-l)/BAR*100+"%;top:"+(slot*24+2)+"px;height:24px";
                btn.onclick=ev=>{
                    ev.stopPropagation();
                    if(part==="orig"){seek(Math.max(start,e[0]));return;}
                    pause(); pos=Math.max(start,e[0]);selected=e;currentBar=-1;refresh();
                };
                track.append(btn);activeCells.push([btn,e]);
            }
            track.style.height=Math.max(30,slots.length*24+5)+"px";
            track.onclick=ev=>seek(start+Math.floor(ev.offsetX/track.clientWidth*BAR));
            parent.append(lane);
        }
    }
    cursor(parent); editState();
}
function editState() {
    const e=selected;
    $("selected").textContent=e ? voices[variant.voices[e[2]]]+" · "+nameOf(e[3]) : "Нота не выбрана";
    $("pitch").value=e?nameOf(e[3]):"";
    for(const key of ["apply","up","down","pitch"]) $(key).disabled=!e||busy;
    $("restore").disabled=!e||!equivalent(e)||busy;
    $("undo").disabled=!undos.length||busy; $("redo").disabled=!redos.length||busy;
    $("dirty").textContent=dirty()?"Изменено нот: "+Object.keys(edits).length:"";
    $("choice").disabled=$("save").disabled=$("wav").disabled=$("mp3").disabled=busy;
}
function time(t) {
    const s=Math.floor(t*rate);return Math.floor(s/60)+":"+String(s%60).padStart(2,"0");
}
function refresh() {
    if(currentBar!==bar()) drawBar();
    $("barno").textContent="Такт "+(bar()+1)+" / "+variant.bars;
    $("clock").textContent=time(pos)+" / "+time(length());
    for(const [el,fraction] of [[$("map"),pos/length()],[$("lanes"),(pos-bar()*BAR)/BAR]]) {
        const left=el.firstChild.lastChild.offsetLeft;
        el.lastChild.style.left=left+(el.clientWidth-left-1)*fraction+"px";
    }
    for(const [btn,e] of activeCells) btn.classList.toggle("sound",pos>=e[0]&&pos<e[1]);
}
function change(e,n,record=true) {
    if(!e || busy || !Number.isInteger(n) || n<0 || n>127) return tell("Допустимы ноты от C-1 до G9",true);
    pause();
    if(record && e[3]!==n){undos.push([e,e[3],n]);redos=[];}
    e[3]=n; selected=e; audition(n);
    if(e.base===n) delete edits[e.idx];else edits[e.idx]=nameOf(n);
    if(e[0]>pos || e[1]<=pos)pos=e[0];
    buffers[1]=null;currentBar=-1;map();refresh();tell("Нота "+nameOf(n)+" · пробел для прослушивания");
}
function historyStep(back) {
    const from=back?undos:redos;
    if(!from.length || busy)return;
    const action=from.pop();(back?redos:undos).push(action);
    change(action[0],action[back?1:2],false);
}
function applyPitch() {
    const m=/^([A-G])([#b]?)(-?\d+)$/i.exec($("pitch").value.trim());
    if(!m) return tell("Пример записи ноты: C#4 или Db4",true);
    change(selected,12*(+m[3]+1)+keys.indexOf(m[1].toUpperCase())+(m[2]==="#"?1:m[2]?-1:0));
}
async function output(format) {
    if(!id || busy || loading)return;
    busy=true;editState(); tell(format?"Создаю "+format.toUpperCase()+"…":"Сохраняю…");
    try {
        const res=await request(format?"/"+format:"/save",{id,edits});
        if(format) {
            const a=document.createElement("a");a.href=URL.createObjectURL(res);
            a.download="variant_"+local(id)+"."+format;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
            tell("Готово · "+a.download);
        } else {
            pause();await catalog();await openScore(res.id,pos,true);
            tell("Сохранено · copies/variant_"+local(res.id)+".json");
        }
    } catch(e) {tell(e.message,true);}
    finally{busy=false;editState();}
}
$("choice").onchange=e=>{e.target.blur();return openScore(e.target.value);};
$("play").onclick=()=>playing()?pause():play();
$("prev").onclick=()=>seek((bar()-1)*BAR);
$("next").onclick=()=>seek(Math.min(variant.bars-1,bar()+1)*BAR);
$("start").onclick=()=>seek(0);
$("loop").onclick=()=>{const resume=playing();pause();loop=!loop;$("loop").classList.toggle("on",loop);if(resume)play();};
for(const b of document.querySelectorAll("[data-mode]")) b.onclick=()=>{mode=+b.dataset.mode;route();};
$("apply").onclick=applyPitch;
$("down").onclick=()=>change(selected,selected[3]-1);
$("up").onclick=()=>change(selected,selected[3]+1);
$("restore").onclick=()=>change(selected,equivalent(selected)[3]);
$("undo").onclick=()=>historyStep(true);
$("redo").onclick=()=>historyStep(false);
$("save").onclick=()=>output(false);
$("wav").onclick=()=>output("wav");
$("mp3").onclick=()=>output("mp3");
window.onresize=()=>{if(variant)refresh();};
window.onbeforeunload=e=>{if(dirty()){e.preventDefault();e.returnValue="";}};
window.onkeydown=e=>{
    if(!variant)return;
    if(e.key==="Escape"){if(preview)preview.stop();pause();e.target.blur();return;}
    if(e.target.tagName==="INPUT"){if(e.key==="Enter"){applyPitch();e.target.blur();}return;}
    if(e.target.tagName==="SELECT")return;
    const action={Space:"play",ArrowLeft:"prev",ArrowRight:"next",ArrowUp:"up",ArrowDown:"down"}[e.code];
    if(action){e.preventDefault();$(action).click();}
    if(e.ctrlKey&&e.code==="KeyZ"){e.preventDefault();historyStep(!e.shiftKey);}
};
window.onunhandledrejection=e=>tell(e.reason.message,true);
(async()=>{
    await catalog();
    original=await get("original");
    await openScore("minor/3d");
})();
