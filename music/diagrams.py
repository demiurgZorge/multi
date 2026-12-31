"""Run python diagrams.py with matplotlib installed to redraw all three maps."""
from collections import Counter
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from play import DEFAULT, notes

ROOT = Path(__file__).resolve().parent
LABELS = [f"{i}{x}" for i in range(1,6) for x in "ab"]
COLORS = ['#e2e8ed','#3184af','#df642c','#76459b']
INK = '#152e43'


def load(path):
    score = json.loads(path.read_text(encoding='utf-8'))
    bars = [[] for _ in range(69)]
    for start,end,ch,key,vel in notes(score,1,69):
        for i in range(start//48,(end-1)//48+1):
            bars[i].append((ch,start-i*48,end-i*48,key))
    return list(map(sorted,bars))


def classify(a,b):
    if a == b:
        return 0
    if [n[:3] for n in a] != [n[:3] for n in b]:
        return 3
    return 1 if len({y[-1]-x[-1] for x,y in zip(a,b)}) == 1 else 2


def panel(ax,title,rows):
    n = len(rows)
    ax.set_xlim(-3,84)
    ax.set_ylim(n+.5,-2.6)
    ax.axis('off')
    def label(x,y,t,size=10,color=INK,weight='normal',align='center'):
        ax.text(x,y,t,ha=align,va='center',color=color,fontsize=size,fontweight=weight)
    label(-2.9,-2,title,14,INK,'bold','left')
    label(77,-2,'ТАКТЫ 9–69',9,'#556775','bold')
    for k in [1,5,9,13,17,21,25,29,33,37,41,45,49,53,57,61,65,69]:
        label(k-.5,-.57,str(k),9)
    for j,s in enumerate(['Все Δ','Сдвиг','Иначе']):
        label(72+5*j,-.57,s,9,INK,'bold')
    for row,(key,left,right) in enumerate(rows):
        label(-1.65,row+.5,key,10,INK,'bold')
        states = list(map(classify,left,right))
        tally = Counter(states[8:])
        print(key,dict(tally))
        for i,status in enumerate(states):
            ax.add_patch(Rectangle((i+.04,row+.075),.92,.85,color=COLORS[status],lw=0))
        for j,num in enumerate([61-tally[0],tally[1],tally[2]+tally[3]]):
            label(72+5*j,row+.5,str(num),10,[INK,'#176688','#b34615'][j],'bold')
    for pos in [8,41,45,59]:
        ax.plot([pos,pos],[-.04,n+.04],lw=1.2,color=INK)
    if n==10:
        for pos in range(2,10,2):
            ax.axhline(pos,xmin=0,xmax=1,lw=.6,color='#a4b4c1')


def main():
    original = load(DEFAULT)
    fig = plt.figure(figsize=(16,10.8),facecolor='white')
    fig.text(.033,.953,'Лунная соната   /   Карта изменений',fontsize=23,weight='bold',color=INK)
    fig.text(.034,.917,'Каждая клетка — один такт. Линии отделяют первые 8 тактов, повтор темы в 42–45 и коду с 60-го такта.',fontsize=12,color=INK)
    for x,c,s in zip([.035,.242,.491,.73],COLORS,['Совпадение','Перенос всех нот','Изменены интервалы','Изменён состав голосов']):
        fig.add_artist(Rectangle((x,.872),.014,.018,transform=fig.transFigure,color=c))
        fig.text(x+.021,.873,s,fontsize=11,color=INK)
    grids = fig.add_gridspec(3,1,left=.032,right=.975,top=.857,bottom=.068,height_ratios=[13,13,8],hspace=.09)
    for j,(folder,title) in enumerate([('full','I. Минимальные изменения относительно оригинала'),('influence','II. Усиленное влияние начала относительно оригинала')]):
        scores = {k:load(ROOT/folder/f'variant_{k}.json') for k in LABELS}
        panel(fig.add_subplot(grids[j]),title,[(k.upper(),original,scores[k]) for k in LABELS])
    panel(fig.add_subplot(grids[2]),'III. Различия между A и B во втором опыте',[(f'{i}',scores[f'{i}a'],scores[f'{i}b']) for i in range(1,6)])
    fig.text(.034,.037,'Справа — число изменённых тактов после восьмого. «Иначе» объединяет оранжевые и фиолетовые клетки.',fontsize=11,color=INK)
    fig.text(.034,.014,'Сравнение учитывает высоту, голос, момент вступления и длительность каждой ноты, включая ноты, которые тянутся из предыдущего такта.',fontsize=9,color='#556775')
    fig.savefig(ROOT/'moonlight_changes.png',dpi=140)


if __name__=='__main__':
    main()
