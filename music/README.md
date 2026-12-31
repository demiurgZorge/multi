# Music — скрипты для фортепиано

**Остановка воспроизведения** — Ctrl+C в активном терминале. В Windows также работает Esc. Команды play.py и play_variant.py сохраняют готовые WAV и MIDI после остановки.

Python 3.10+. Из корня проекта в PowerShell

```powershell
cd music
python -m pip install -r requirements.txt
python play.py
python play.py moonlight.json --bars 5-8 --solo melody --bpm 48
python play.py moonlight.json --bars 1-9 --no-play
```

По умолчанию звучит первая часть сонаты № 14 Бетховена целиком.
Сначала создаются MIDI и WAV в output, затем запускается WAV.
Windows использует winsound, macOS — afplay, Linux — aplay или ffplay.
Нужен только экспорт — добавьте --no-play. Синтез аддитивный, без сэмплов и педали.
Для другого тембра откройте MIDI в секвенсоре. У каждого голоса свой MIDI-канал.

## Как править ноты

Скопируйте moonlight.json в variant.json и измените строки нужных тактов.
Сравните версии командой python play.py variant.json --bars 4-9.
Для каждой версии используйте отдельное имя файла, иначе экспорт перезапишется.

- bpm задаёт четверти в минуту. voices задаёт имена голосов и их MIDI velocity (1–127).
- Такт содержит 48 единиц, четверть — 12, триольная восьмая — 4.
- Каждый голос начинает отсчёт с нуля в каждом такте. Пропущенный голос молчит, ранее взятые ноты продолжаются до конца своей длительности.
- C4 — до первой октавы. G#3 и Ab3 равнозначны. Без длительности нота занимает 4 единицы.
- C#2+G#2+C#3:48 — аккорд на целый такт. Ноты идут подряд, @36 переносит позицию на начало последней четверти. Можно вернуться назад для наложения голосов.
- --bars задаёт включительный диапазон. Длинные ноты обрезаются на границах, звучащие на входе берутся заново.

## Источник нот

Ludwig van Beethoven, Op. 27 № 2, I. Adagio sostenuto. Berners, 1908, ред. A. Winterberger.
[Mutopia Project, Stewart Holmes, 2007, № 276](https://github.com/MutopiaProject/MutopiaProject/blob/master/ftp/BeethovenLv/O27/moonlight/moonlight-lys/moonlight1-a4.ly).
Нотные данные moonlight.json и их музыкальные экспорты — [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/).
Преобразование из LilyPond в JSON по трём голосам, энгармонические замены,
фиксированные громкости голосов и темп 54. Аппликатура и исполнительские пометки опущены.

## Синхронное сравнение с оригиналом

В наушниках оригинал слышен слева, вариант справа. При совпадении партий
звук ощущается в центре. Оба канала собраны в один WAV с общей шкалой времени
и громкости. Для прослушивания обеих партий по центру добавьте --mono.

```powershell
python compare.py 4a
python compare.py 4a --mono --bars 1-12
python compare.py 4a --full --bars 39-48
python compare.py 4a --short
python compare.py 5b --solo bass --bpm 48
```

Номера 1a–5b по умолчанию запускают второй опыт (--influence).
Флаг --full выбирает первый полный опыт, --short — восемь тактов.
Номера 1–5 запускают первые пять тактов. Остановка — Ctrl+C или Esc в Windows.
Результат сохраняется в output/compare. Для одного экспорта добавьте --no-play.

## Опыт III — минор и джазовая гармония

[Десять полных версий 1C–5D](minor/README.md) запускаются без дополнительных флагов.
Например, `python play_variant.py 3c` или `python compare.py 3d --bars 1-12`.
