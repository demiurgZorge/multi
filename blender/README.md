# MICA Studio 2

Композитор для MICA 01. Сцены описываются в JSON, а Blender создаёт обычные ключевые кадры. Работает локально, без pip и облачных сервисов.

## Первый запуск

1. Откройте [assets/MICA_01.blend](assets/MICA_01.blend) в Blender.
2. В **Scripting → Text Editor → Open** выберите внешний [MICA_Studio.py](MICA_Studio.py) из этой папки. Оставьте все соседние каталоги на месте. Встроенный MICA_01.py в модели запускает сборку скелета, для просмотра он не нужен.
3. Наведите мышь на текст и нажмите **Alt+P**. В 3D View откройте **N → MICA**. Выберите «Передача и диалог» и нажмите **Пробел**. Цифровой 0 переключает вид камеры.
4. Кнопка «Исходный взмах» возвращает исходную сцену. Повторите Alt+P после перезапуска Blender или изменения кода.

Групповая сцена создаётся для временного просмотра. Перед переключением сохраните важные правки в JSON или отдельном .blend через Save As. При переключении Studio удаляет свой предыдущий предпросмотр. Сохраните исходную модель отдельно.

## Команды Windows

В каталоге blender после Alt+P выполните любую команду.

```powershell
python MICA_Studio.py status
python MICA_Studio.py motions
python MICA_Studio.py hello mirror=true duration=3
python MICA_Studio.py walk
python MICA_Studio.py add wave side=L duration=2
python MICA_Studio.py validate scenarios/exchange.json
python MICA_Studio.py scene scenarios/exchange.json
python MICA_Studio.py frame 80
python MICA_Studio.py pose
python MICA_Studio.py route
python MICA_Studio.py original
```

Для собственного сценария скопируйте один из примеров и передайте его путь команде scene. В Blender можно выбрать текст MICA_exchange.json на панели MICA и нажать «Собрать из JSON». Тексты в .blend сохраняют свои правки. Дисковые примеры перечитываются при Alt+P.

## Сравнение походок

Нажмите **N → MICA → Сравнение походок → Собрать** и запустите цикл пробелом. Можно сравнить до 8 роботов, смешивать 10 стилей и менять 24 параметра каждого робота. Из терминала выполните `python MICA_Studio.py gait count=5`.

[Настройки, сохранение и управление через API](docs/gait.md)

## Персонажи

В панели N → MICA выберите **Кот**, **Официант** или **MICA**. Команда действует на всех актёров текущей сцены и следующие сценарии. Смена персонажа сохраняет текущий кадр и камеру. Фон и пол студии тёмно-зелёные. После обновления откройте внешний MICA_Studio.py заново и нажмите Alt+P.

```powershell
python MICA_Studio.py waiter
python MICA_Studio.py boxing
python MICA_Studio.py render boxing device=CUDA width=960 height=540 samples=16
python MICA_Studio.py jobs
python MICA_Studio.py mica
```

Для рендера с уже настроенной камерой опустите имя сценария после render. HTTP-команды POST /cat, POST /waiter и POST /mica используют обычный ключ MICA. GET /status возвращает поле character.

Модель CHAR_WAITER_01 строится при первом выборе из [characters/waiter.py](characters/waiter.py). У неё общий с MICA скелет, расширенная постановка плеч и визуально укороченные ноги. На руках с заданными контактами сохраняется исходная постановка плеча. Фартук следует за бёдрами без симуляции ткани. В крайних позах возможны пересечения с одеждой. Выражение лица фиксировано.

Проверка из папки blender при наличии Blender в PATH

```powershell
blender -b assets/MICA_01.blend --python-exit-code 1 -P tests/waiter.py
```

## Полосатый кот

После обновления заново откройте внешний MICA_Studio.py в Blender и нажмите Alt+P. Один раз выберите кота. Команда tabby_walk запускает четыре секунды ходьбы на месте с поворотом головы, взмахом лапы и кивком. Этот сценарий работает и с другими персонажами.

```powershell
python MICA_Studio.py cat
python MICA_Studio.py tabby_walk
```

Для портретного кадра с запасом места для хвоста можно поставить отдельную камеру и отрендерить текущую сцену.

```powershell
python MICA_Studio.py camera type=ORTHO scale=2.53 position=[0.75,-6,1.37] target=[0.04,0,1.03]
python MICA_Studio.py render device=CUDA width=768 height=896 samples=32
python MICA_Studio.py jobs
```

Вернуть прежнюю камеру можно командой `python MICA_Studio.py camera reset=true`. Для переключения на робота выполните `python MICA_Studio.py mica`.

[Кот](characters/cat.py) использует скелет MICA. Пряди шерсти следуют за поверхностью тела, хвост качается по синусоиде. Отдельной симуляции столкновений нет. Подушечки передних лап привязаны к первым фалангам. Для групповых сцен используется одна общая сетка. Первый выбор кота может занять несколько секунд.

## Бой с тенью

[boxing.json](scenarios/boxing.json) задаёт 8 серий по 40 кадров при 16 кадрах/с. Всего 20 секунд и 21 удар. Камера делает полный оборот и дважды меняет дистанцию от 5,35 до 6,55 м и обратно.

```powershell
python MICA_Studio.py boxing
python MICA_Studio.py render boxing device=CUDA width=960 height=540 samples=16
python MICA_Studio.py jobs
```

Первая команда нужна только для предпросмотра. Вторая сама загружает сценарий. В каждой серии `advance` задаёт шаг вперёд в метрах, `hits` содержит пары из смещения в кадрах от начала серии и вида удара. Варианты ударов — `jab`, `cross`, короткий хук `hook_L/R`, широкий боковой `wide_L/R` и удар по корпусу `body_L/R`. После серии робот выполняет `exit` (уклон slip, нырок roll или оттяжка pull) с перемещением `move` по X и Y в метрах. Вперёд соответствует −Y. На шкале времени отмечены удары и уходы.

## Съёмка из агента

[Камера, свет, получение PNG и запись MP4 через HTTP](docs/agent.md)

Для быстрого теста выполните команды из каталога blender после Alt+P.

```powershell
python MICA_Studio.py render door
python MICA_Studio.py jobs
```

Дождитесь состояния done. Поле path содержит путь к ролику. Для съёмки текущей сцены с настроенной камерой используйте render без имени примера.

## Что посмотреть

| Сценарий | Содержание |
|---|---|
| [exchange](scenarios/exchange.json) | Рукопожатие, реплики, захват кубика, передача и установка на подставку |
| [route](scenarios/route.json) | Захват, перенос, обход колонны, приветствие свободной рукой и поворот |
| [door](scenarios/door.json) | Поворот дверцы вокруг петли с удержанием ручки |
| [duet](scenarios/duet.json) | Два робота идут на позиции, приседают и радуются вместе |
| [demo](scenarios/demo.json), [greeting](scenarios/greeting.json), [hands](scenarios/hands.json), [blend](scenarios/blend.json), [travel](scenarios/travel.json) | Пять исходных примеров Studio 1 |

## Библиотека

150 движений включают 47 параметрических примитивов и 103 составных действия. Из них 26 бытовых, 26 жестов, 25 эмоциональных реакций и 26 спортивных. Команда catalog выдаёт описания, длительности, параметры, маски костей, исходные и конечные положения. Команда timeline показывает развёрнутые события текущего сценария.

[Архитектура, JSON, HTTP, ограничения и тесты](docs/architecture.md)
