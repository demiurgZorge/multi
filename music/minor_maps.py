"""Draw maps for the third Moonlight experiment. Requires matplotlib."""
from matplotlib.colors import LinearSegmentedColormap
from diagrams import DEFAULT, ROOT, INK, COLORS, Rectangle, panel, load, plt

LABELS = [f"{i}{x}" for i in range(1,6) for x in "cd"]


def scores(folder, labels):
    return {k:load(ROOT/folder/f"variant_{k}.json") for k in labels}


def overview(original, studies):
    fig = plt.figure(figsize=(16,10.8),facecolor="white")
    fig.text(.033,.95,"Лунная соната   /   Как меняются 69 тактов",fontsize=23,weight="bold",color=INK)
    fig.text(.034,.916,"Одна клетка — один такт. Вертикальные линии выделяют начало, повтор темы в тактах 42–45 и коду с 60-го такта.",fontsize=12,color=INK)
    labels = ["Совпадение","Транспозиция","Изменены интервалы","Изменён состав голосов"]
    for x,c,s in zip([.035,.242,.491,.73],COLORS,labels):
        fig.add_artist(Rectangle((x,.872),.014,.018,transform=fig.transFigure,color=c))
        fig.text(x+.021,.873,s,fontsize=11,color=INK)
    grid = fig.add_gridspec(3,1,left=.032,right=.975,top=.857,bottom=.068,height_ratios=[13,8,13],hspace=.10)
    panel(fig.add_subplot(grid[0]),"I. Минорные версии C и D относительно оригинала",
          [(k.upper(),original,s) for k,s in studies.items()])
    panel(fig.add_subplot(grid[1]),"II. Где расходятся C и D внутри каждой пары",
          [(str(i),studies[f"{i}c"],studies[f"{i}d"]) for i in range(1,6)])
    previous = scores("influence", [f"{i}{x}" for i in range(1,6) for x in "ab"])
    panel(fig.add_subplot(grid[2]),"III. Для сравнения — предыдущие версии A и B относительно оригинала",
          [(k.upper(),original,s) for k,s in previous.items()])
    fig.text(.034,.037,"Справа указаны итоги за такты 9–69. «Сдвиг» означает перенос всех нот такта на один интервал. «Иначе» объединяет два последних цвета.",fontsize=10.5,color=INK)
    fig.text(.034,.014,"Сравниваются высоты, голоса, моменты вступления и длительности. В такте учитываются и ноты, которые продолжаются из предыдущего.",fontsize=9.5,color="#556775")
    fig.savefig(ROOT/"moonlight_cd.png",dpi=135)
    plt.close(fig)


def changes(a,b,ch):
    left = [x for x in a if x[0]==ch]
    right = [x for x in b if x[0]==ch]
    assert [x[:3] for x in left]==[x[:3] for x in right]
    return sum(x!=y for x,y in zip(left,right)),len(left)


def voices(original, studies):
    fig = plt.figure(figsize=(16,11),facecolor="white")
    fig.text(.035,.946,"Серия C/D   /   Какие голоса изменились",fontsize=23,weight="bold",color=INK)
    fig.text(.036,.91,"Насыщенность цвета показывает долю изменённых высот внутри одного голоса за такт. Транспозиции тоже учитываются.",fontsize=11.5,color=INK)
    palette=LinearSegmentedColormap.from_list("ink",["#e2e8ed","#95d5ca","#249891","#084563"])
    for j,x in enumerate([.036,.175,.314,.453,.592]):
        fig.add_artist(Rectangle((x,.87),.018,.018,transform=fig.transFigure,color=palette(j/4)))
        fig.text(x+.024,.871,f"{j*25} %",fontsize=11,color=INK)
    fig.text(.735,.871,"Белый — голос молчит",fontsize=11,color=INK)
    grid=fig.add_gridspec(3,1,left=.036,right=.975,top=.85,bottom=.06,hspace=.10)
    for ch,title in enumerate(["Мелодия","Триоли","Бас"]):
        ax=fig.add_subplot(grid[ch])
        ax.set_xlim(-3,76)
        ax.set_ylim(10.2,-2.7)
        ax.axis("off")
        ax.text(-3,-1.83,title,color=INK,weight="bold",fontsize=15)
        ax.text(72.7,-1.83,"Тактов с правкой",fontsize=10,color=INK,ha="center")
        for i in range(1,70,4):
            ax.text(i-.5,-.24,str(i),ha="center",fontsize=9,color=INK)
        for r,(label,variant) in enumerate(studies.items()):
            ax.text(-1.45,r+.5,label.upper(),ha="center",va="center",fontsize=10,weight="bold",color=INK)
            pairs=[changes(a,b,ch) for a,b in zip(original,variant)]
            for i,(count,total) in enumerate(pairs):
                if total:
                    ax.add_patch(Rectangle((i+.04,r+.07),.92,.86,lw=0,color=palette(count/total)))
            ax.text(72.7,r+.5,str(sum(n>0 for n,t in pairs)),ha="center",va="center",weight="bold",color=INK)
        for p in [8,41,45,59]:
            ax.plot([p,p],[0,10],lw=1,color=INK)
        for p in range(2,10,2):
            ax.axhline(p,color="#b7c5cf",lw=.6)
    fig.text(.036,.029,"Здесь счёт ведётся по всем 69 тактам. Сравнение с оригиналом по нотам не измеряет силу эмоционального изменения.",fontsize=10.5,color=INK)
    fig.savefig(ROOT/"moonlight_cd_voices.png",dpi=135)
    plt.close(fig)


if __name__=="__main__":
    original=load(DEFAULT)
    studies=scores("minor",LABELS)
    overview(original,studies)
    voices(original,studies)
