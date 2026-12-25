"""Кастинг по биографиям. Использует настройки и нумерацию faces20.py.
python faces_bio20.py --url http://192.168.1.71:8188
python faces_bio20.py --only 1 2 3 --dry-run
python faces_bio20.py --mode bio --same-seed
python faces_bio20.py --mode neutral
"""
import argparse

from faces20 import FACES, main as run_series, portrait

# Уровни ЭИ условны и заданы автором для роли. По портрету ЭИ не измеряем.
LEVELS = ("very low", "low", "moderate", "high", "very high")
# Роль, предпосылки, ЭИ, характер, реакция в конкретной ситуации.
ROLES = [
    ("Тяжелоатлетка · суровость", "A national weightlifting champion who now coaches beginners.", 5,
     "Stern and disciplined.", "She catches a rookie hiding panic after a failed lift. Quiet reassurance softens her stern expression for an instant."),
    ("Скрипачка · надменность", "A first violinist who won her orchestra seat at seventeen.", 2,
     "Haughty and competitive.", "She mistakes a colleague's embarrassed pause for admiration. A trace of smug satisfaction lingers."),
    ("Доярка · наивность", "A dairy worker on her family's farm in rural Belarus.", 3,
     "Trusting and naive.", "She takes a teasing promise of a paid holiday literally. A tentative delighted smile is just beginning."),
    ("Стажёрка мэрии · подобострастие", "A municipal intern hoping for a permanent post after six months of unpaid work.", 4,
     "Obsequious with people in power.", "She senses the mayor wants agreement before he finishes speaking. A small eager smile appears a beat too early."),
    ("Боксёрша · вспыльчивость", "A professional boxer who has just lost a close decision.", 1,
     "Impulsive and quick to take offense.", "She hears an insult in a sincere offer of help. A flash of indignation interrupts her composure."),
    ("Археолог · растерянность", "An archaeologist back from a three-month field expedition.", 3,
     "Usually methodical, now bewildered.", "She has just heard two incompatible accounts of a missing find. Her expression stalls in uncertainty."),
    ("Диспетчер скорой · самообладание", "An emergency dispatcher who trains new night shift operators.", 5,
     "Composed and attentive.", "She recognizes fear behind an angry complaint. A moment of concern settles into calm concentration."),
    ("Наследница · высокомерие", "The heiress to an industrial group, newly appointed to its board.", 5,
     "Arrogant and socially perceptive.", "She notices a rival seeking approval and deliberately withholds it. A flicker of amusement escapes her formal courtesy."),
    ("Лаборантка · буквальность", "A quality control technician on her first independent shift at a water plant.", 1,
     "Blunt, literal and conscientious.", "She takes sarcastic congratulations at face value. She looks quietly pleased with herself."),
    ("Реставратор · подозрительность", "A painting conservator who once exposed a forged provenance.", 4,
     "Guarded and skeptical.", "She notices a collector rehearsing his surprise. Her polite interest cools into restrained doubt."),
    ("Кукольница · застенчивость", "A puppet maker presenting her work in public for the first time.", 4,
     "Shy and considerate.", "She senses that a fellow artist feels overlooked. Her bashful pleasure at the applause turns to gentle concern."),
    ("Бригадир · властность", "A shipyard forewoman promoted ahead of an experienced colleague.", 2,
     "Commanding and impatient.", "She mistakes reluctant silence for agreement. She looks confidently satisfied that the matter is settled."),
    ("Переводчица · самоирония", "A conference interpreter who learned two languages at home.", 5,
     "Quick-witted and self-deprecating.", "She catches her own accidental pun and senses the room relax. She almost laughs at herself."),
    ("Бухгалтер · обидчивость", "A payroll accountant who has covered for an absent manager all winter.", 2,
     "Diligent but easily hurt.", "She hears a routine correction as public humiliation. She tries to conceal a moment of wounded pride."),
    ("Спасательница · решительность", "A mountain rescue volunteer just back from her first mission as team leader.", 3,
     "Decisive and protective.", "She notices a teammate hesitate and silently resolves to take the difficult assignment herself. A look of firm resolve."),
    ("Шахматистка · невозмутимость", "A tournament chess player who has spent years playing rapid matches.", 1,
     "Unflappable and absorbed in calculation.", "She misses the emotional weight of a friend's confession and continues thinking through a move. A distant, absorbed expression."),
    ("Флористка · услужливость", "A florist running a small station kiosk with her sister.", 2,
     "Anxious to please and afraid of conflict.", "She mistakes a customer's distraction for disapproval. An apologetic smile forms before anyone complains."),
    ("Адвокат · сдержанная ирония", "A defense lawyer who started as a court clerk.", 4,
     "Dryly ironic and observant.", "She spots a witness trying to save face and lets a minor contradiction pass. A hint of knowing amusement."),
    ("Геодезист · упрямство", "A land surveyor who spent the summer mapping remote islands.", 1,
     "Stubborn and fiercely independent.", "She mistakes a colleague's worry for a challenge to her competence. A brief look of defiance."),
    ("Пекарь · добродушие", "A night baker who took over a neighborhood bakery from her aunt.", 3,
     "Warm, patient and open.", "She sees a new apprentice finally master a difficult recipe. Quiet pride brightens her expression."),
]


def profiles(mode):
    if len(ROLES) != len(FACES):
        raise ValueError("Для каждого исходного портрета нужна одна роль")
    for (age, _, _), (label, bio, level, trait, scene) in zip(FACES, ROLES):
        if mode == "bio":
            yield age, label.split(" · ")[0], bio
        else:
            details = f"{bio} {trait} Her emotional intelligence is {LEVELS[level-1]}."
            if mode == "scene":
                details += " " + scene
            yield age, f"{label} · ЭИ {level}/5", details


def main():
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--mode", choices=("scene", "neutral", "bio"), default="scene")
    options, rest = parser.parse_known_args()
    mode = options.mode
    titles = {"scene": "Биография, характер, ЭИ и реакция",
              "neutral": "Биография, характер и ЭИ без реакции",
              "bio": "Только биография"}
    def make_prompt(age, details):
        if mode == "scene":
            return portrait(age, details, "subtle spontaneous expression, understated acting")
        return portrait(age, details)
    run_series(list(profiles(mode)), make_prompt, f"faces_bio20_{mode}",
               titles[mode], __doc__ + "\n--mode scene, neutral или bio", argv=rest)


if __name__ == "__main__":
    main()
