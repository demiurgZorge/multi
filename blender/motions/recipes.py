"""Compound clips. Each part uses a fraction of the recipe duration."""
recipes = {}


def part(motion, side=None, angle=None, reps=None, begin=0, end=1, **params):
    if side: params['side'] = side
    if angle is not None: params['angle'] = angle
    if reps: params['reps'] = reps
    return dict(motion=motion, params=params, begin=begin, end=end)


def recipe(key, title, seconds, *parts):
    if key in spec:
        raise ValueError(key)
    recipes[key] = parts
    reg(category, [(key, title, seconds, dict(mirror=False))])


def expand(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get('clips'), list):
        raise ValueError('Expected clips array')
    if len(doc['clips']) > 96: raise ValueError('Maximum 96 source clips')
    fps = int(num(doc.get('fps',16),8,60,'fps'))
    result, cursor = [], 0
    for c in doc['clips']:
        if not isinstance(c,dict): raise ValueError('Expected clip')
        key = c.get('motion')
        if not isinstance(key,str): raise ValueError('Expected motion')
        m = spec.get(aliases.get(key,key))
        if not m: raise ValueError('Unknown motion: '+key)
        a = round(num(c.get('start',cursor/fps),0,120,'start')*fps)
        n = round(num(c.get('duration',m['duration']),.25,120,'duration')*fps)
        cursor = max(cursor,a+n)
        if key not in recipes:
            result.append(dict(c,start=a/fps))
            continue
        check(c,'motion start duration params priority weight mode fade_in fade_out')
        raw = c.get('params',{})
        check(raw,'mirror')
        mirror = raw.get('mirror',False)
        if type(mirror)!=bool: raise ValueError('mirror must be boolean')
        for item in recipes[key]:
            p = item['params'].copy()
            name = item['motion']
            if mirror:
                name = {'look_left':'look_right','look_right':'look_left'}.get(name,name)
                side = p.get('side',spec[name]['params'].get('side'))
                if side in ('L','R'): p['side'] = 'L' if side=='R' else 'R'
            first,last = round(n*item['begin']),round(n*item['end'])
            clip_data = {} if spec[name]['layer']=='base' else c.copy()
            result.append(dict(clip_data,motion=name,params=p,start=(a+first)/fps,duration=(last-first)/fps))
    return dict(doc,clips=result)


L,Rt,H = 'L','R','both'
p = part
category = 'household'
recipe('drink','Поднести чашку ко рту',3,p('curl',Rt,130),p('fist',Rt,42),p('look_up',angle=12,begin=.3,end=.75))
recipe('pour','Налить из кувшина',3,p('reach',Rt,65),p('fist',Rt,44),p('wrist_turn',Rt,86,begin=.3,end=.8),p('look_down'))
recipe('stir','Помешать ложкой',3,p('reach',Rt,55),p('fist',Rt,38),p('wrist_wave',Rt,21,4),p('look_down',angle=20))
recipe('wipe_table','Протереть стол',3,p('sweep',Rt,41),p('bow',angle=18),p('wrist_extend',Rt))
recipe('wash_window','Протереть стекло',3,p('sweep',L,48),p('wrist_wave',L,20,4),p('look_left',angle=19))
recipe('type','Печатать',4,p('reach',H,48),p('tap',L,37,6),p('tap',Rt,40,5,.1),p('look_down'))
recipe('mouse_click','Щёлкнуть мышью',1.6,p('reach',Rt,49),p('tap',Rt,25,1,.3,.8))
recipe('dial','Набрать номер',3,p('reach',Rt,72),p('point',Rt),p('tap',Rt,29,4,.15,.88),p('tilt_head',L))
recipe('check_watch','Проверить часы',2,p('reach',L,62),p('wrist_turn',L),p('look_down'),p('twist',L,18))
recipe('read_book','Читать книгу',4,p('reach',H,58),p('wrist_turn',H,56),p('look_down',angle=24),p('scan',angle=9))
recipe('turn_page','Перелистнуть страницу',2,p('reach',L,59),p('sweep',Rt,22),p('finger_roll',Rt),p('look_down'))
recipe('knock','Постучать в дверь',2,p('beckon',Rt,16,3),p('fist',Rt),p('lean_side',Rt,7))
recipe('ring_bell','Нажать звонок',2,p('reach',L,89),p('point',L),p('tap',L,33,1,.35,.8))
recipe('turn_key','Повернуть ключ',2,p('reach',Rt,64),p('fist',Rt,49),p('wrist_turn',Rt,81,begin=.22,end=.9))
recipe('pull_rope','Тянуть верёвку',3,p('curl',H,94,2),p('fist',H),p('lean_back'))
recipe('push_cart','Толкать тележку',3,p('reach',H,64),p('fist',H,48),p('bow',angle=12))
recipe('carry_box','Держать коробку',3,p('reach',H,55),p('wrist_turn',H,85),p('lean_back',angle=7))
recipe('lift_box','Поднять коробку',3,p('squat',depth=.26),p('reach',H,42,begin=.25,end=.68),p('reach',H,75,begin=.6),p('finger_roll',H,36,1,.3,.85))
recipe('inspect','Рассмотреть в руке',3,p('reach',L,74),p('wrist_turn',L,77),p('tilt_head',L,15),p('look_down',angle=16))
recipe('unlock_phone','Провести пальцем по экрану',2,p('reach',L,63),p('sweep',Rt,12),p('point',Rt),p('look_down',angle=18))
recipe('paint','Красить кистью',3,p('beckon',Rt,27,3),p('wrist_wave',Rt,16,3),p('fist',Rt,45))
recipe('hammer','Забить гвоздь',3,p('curl',Rt,108,3),p('fist',Rt),p('bow',angle=17),p('look_down'))
recipe('dust_off','Стряхнуть пыль с рук',2,p('reach',H,43),p('wrist_wave',H,22,4),p('finger_roll',H,30,2))
recipe('stretch_morning','Потянуться после сна',4,p('raise_arm',H),p('finger_roll',H),p('lean_back'),p('breathe'))
recipe('listen_door','Прислушаться у двери',3,p('lean_side',Rt,15),p('look_left',angle=54),p('tilt_head',Rt),p('fist',L,20))
recipe('search_floor','Искать на полу',4,p('squat',depth=.18),p('look_down'),p('scan',angle=39),p('bow',angle=18))
category = 'gesture'
recipe('hello','Приветствовать кивком и рукой',2.5,p('wave',Rt),p('nod',angle=17,reps=1))
recipe('farewell','Прощаться двумя руками',3,p('wave',H,21,3),p('lean_side',L,8))
recipe('salute','Приветствие поднятой ладонью',2,p('stop_sign',Rt,84),p('nod',angle=13,reps=1))
recipe('come_here','Позвать к себе',2.5,p('beckon',L,31,3),p('finger_roll',L,43,3),p('nod'))
recipe('go_away','Отослать прочь',2,p('sweep',Rt,49),p('shake',angle=18),p('wrist_extend',Rt))
recipe('after_you','Пропустить вперёд',3,p('spread',L,68),p('wrist_turn',L,74),p('bow',angle=22))
recipe('show_way','Указать направление',2,p('spread',Rt,88),p('point',Rt),p('look_right'))
recipe('point_far','Указать вдаль',2,p('reach',Rt,97),p('point',Rt),p('look_up',angle=9))
recipe('point_floor','Указать вниз',2,p('reach',L,32),p('point',L),p('look_down'))
recipe('point_sky','Указать вверх',2,p('raise_arm',L),p('point',L),p('look_up'))
recipe('approve','Одобрить',2,p('reach',Rt,69),p('thumb_up',Rt),p('nod',reps=1))
recipe('double_like','Показать два больших пальца',2,p('reach',H,76),p('thumb_up',H),p('lean_back',angle=8))
recipe('peace','Показать знак мира',2,p('stop_sign',L,71),p('victory',L),p('tilt_head',Rt))
recipe('wait','Попросить подождать',2,p('stop_sign',L),p('point',Rt),p('reach',Rt,48))
recipe('halt','Остановить обеими ладонями',2,p('stop_sign',H,77),p('lean_back'))
recipe('deny','Отказаться',2,p('stop_sign',Rt,56),p('shake',angle=28))
recipe('ask','Задать вопрос',2,p('tilt_head',L),p('spread',H,41),p('wrist_turn',H))
recipe('explain','Объяснять',3,p('sweep',L,26),p('beckon',Rt,17,2),p('nod',angle=9))
recipe('count','Считать на пальцах',3,p('stop_sign',L,57),p('finger_roll',L,63,1),p('look_left',angle=20))
recipe('swear','Принести присягу',3,p('stop_sign',Rt,83),p('look_up',angle=10),p('breathe'))
recipe('take_floor','Попросить слова',2,p('raise_arm',Rt),p('point',Rt),p('lean_side',L,9))
recipe('quiet','Успокоить движением рук',3,p('reach',H,51),p('wrist_extend',H,32),p('nod',angle=10,reps=3))
recipe('welcome','Раскрыть объятия',3,p('spread',H,73),p('lean_back',angle=11),p('nod',reps=1))
recipe('thanks','Поблагодарить',2,p('bow',angle=28),p('nod',angle=12,reps=1),p('curl',Rt,97))
recipe('surrender','Сдаться',3,p('raise_arm',H,134),p('shake',angle=13),p('wrist_extend',H))
recipe('present','Представить собеседника',3,p('twist',L,26),p('sweep',L,36),p('look_left',angle=31),p('wrist_turn',L))
category = 'emotion'
recipe('joy','Радоваться',2,p('pump',H),p('look_up'),p('fist',H))
recipe('triumph','Ликовать',3,p('up',height=.17),p('raise_arm',H,138),p('victory',H))
recipe('laugh','Смеяться',3,p('lean_back'),p('breathe',angle=2.6,reps=5),p('nod',angle=11,reps=5))
recipe('relief','Вздохнуть с облегчением',3,p('breathe',angle=2.6),p('look_up',angle=13,end=.55),p('bow',angle=9,begin=.53))
recipe('pride','Гордиться',3,p('lean_back',angle=9),p('look_up',angle=14),p('spread',H,24),p('fist',H,31))
recipe('sad','Поникнуть',3,p('look_down',angle=38),p('bow',angle=15),p('spread',H,5))
recipe('sob','Всхлипывать',3,p('look_down'),p('shrug',angle=18),p('nod',angle=10,reps=4),p('bow',angle=16))
recipe('afraid','Испугаться',1.6,p('lean_back',angle=17),p('guard'),p('shake',angle=11,reps=3))
recipe('panic','Запаниковать',3,p('wave',H,23,5),p('scan',angle=55,reps=3),p('sway',angle=12,reps=3))
recipe('surprise','Удивиться',1.7,p('spread',H,64),p('look_up',angle=19),p('lean_back',angle=15))
recipe('disgust','Отшатнуться с отвращением',2,p('twist',Rt),p('look_left'),p('stop_sign',L),p('lean_back'))
recipe('angry','Разозлиться',2,p('fist',H,79),p('bow',angle=12),p('look_up',angle=8),p('shrug'))
recipe('rage','В ярости потрясти кулаком',2,p('pump',Rt,31,4),p('fist',H),p('shake',angle=14,reps=3))
recipe('doubt','Засомневаться',3,p('tilt_head',Rt),p('shake',angle=12,reps=1),p('shrug',angle=9))
recipe('curious','Заинтересоваться',3,p('bow',angle=21),p('tilt_head',L),p('look_up',angle=13))
recipe('suspicious','Оглянуться с подозрением',3,p('twist',Rt,33),p('look_right',angle=61),p('lean_side',L,8))
recipe('shy','Засмущаться',3,p('look_down',angle=21),p('look_left',angle=27),p('tilt_head',L),p('finger_roll',H,29,2))
recipe('impatient','Нетерпеливо ждать',3,p('sway',angle=6,reps=2),p('look_right',angle=23),p('tap',Rt,40,6))
recipe('bored','Скучать',4,p('lean_side',L,11),p('tilt_head',L),p('scan',angle=23),p('look_down',angle=13))
recipe('sleepy','Клевать носом',4,p('nod',angle=26,reps=2),p('bow',angle=13),p('sway',angle=5,reps=1))
recipe('confused','Растеряться',3,p('scan',angle=41),p('shrug'),p('spread',H,33),p('wrist_turn',H))
recipe('determined','Собраться с духом',3,p('fist',H),p('nod',angle=14,reps=1),p('breathe',angle=2.5))
recipe('disappointed','Разочарованно покачать головой',3,p('look_down',angle=23),p('shake',angle=20,reps=2),p('bow',angle=10))
recipe('awe','Замереть в восхищении',3,p('look_up',angle=29),p('spread',H,37),p('finger_roll',H,24))
recipe('flinch','Вздрогнуть',1,p('shrug',angle=19),p('look_down',angle=17),p('guard',angle=92))
category = 'sport'
recipe('jab','Джеб',1,p('punch',L),p('fist',H),p('twist',Rt,13))
recipe('cross','Кросс',1.2,p('punch',Rt,94),p('fist',H),p('twist',L,27))
recipe('one_two','Двойка ударов',2,p('punch',L,end=.52),p('punch',Rt,92,begin=.48),p('fist',H),p('sway',angle=5,reps=1))
recipe('block','Боксёрский блок',2,p('guard',angle=122),p('fist',H),p('bow',angle=10))
recipe('duck','Нырок под удар',2,p('squat',depth=.21),p('guard'),p('lean_side',L,16),p('fist',H))
recipe('dodge','Уклон от удара',1.5,p('lean_side',Rt,21),p('twist',Rt,22),p('guard'))
recipe('speed_bag','Серия ударов по груше',3,p('punch',L,76,4,end=.9),p('punch',Rt,83,4,.1),p('fist',H))
recipe('biceps','Подъём гантелей',4,p('curl',H,119,3),p('fist',H,49),p('wrist_turn',H,82))
recipe('alternate_curl','Попеременный подъём гантелей',4,p('curl',L,105,2,end=.8),p('curl',Rt,105,2,.2),p('fist',H))
recipe('press','Жим вверх',3,p('pump',H,34,3),p('fist',H),p('lean_back',angle=6))
recipe('lateral_raise','Разведение гантелей',3,p('spread',H,91),p('fist',H,51),p('wrist_flex',H,17))
recipe('front_raise','Подъём веса перед собой',2,p('reach',H,87),p('fist',H),p('lean_back',angle=5))
recipe('front_squat','Присед с вытянутыми руками',3,p('squat',depth=.31),p('reach',H,87))
recipe('overhead_squat','Присед с поднятыми руками',3,p('squat',depth=.24),p('raise_arm',H,163))
recipe('squat_set','Серия приседаний',5,p('squat',depth=.23,reps=3),p('guard',angle=93))
recipe('rebound','Прыжок за мячом',2,p('up',height=.32),p('raise_arm',H,164,begin=.23,end=.8),p('look_up'))
recipe('jump_shot','Бросок в прыжке',2,p('up',height=.22),p('raise_arm',Rt,143,begin=.24,end=.79),p('wrist_flex',Rt,42,begin=.45,end=.79))
recipe('skip_rope','Прыжок со скакалкой',1.5,p('up',height=.11),p('spread',H,31),p('wrist_wave',H,22,2),p('fist',H))
recipe('balance','Балансировать',4,p('spread',H,90),p('sway',angle=12,reps=2),p('look_down',angle=13))
recipe('stretch_side','Боковая растяжка',3,p('raise_arm',L),p('lean_side',Rt,23),p('look_up'))
recipe('stretch_back','Разминка спины',3,p('bow',angle=41),p('reach',H,38),p('look_down'))
recipe('torso_drill','Разминка с поворотами',4,p('spread',H,86),p('twist',L,35,end=.5),p('twist',Rt,35,begin=.5))
recipe('ski','Оттолкнуться палками',3,p('bow',angle=32),p('squat',depth=.13),p('curl',H,72),p('fist',H))
recipe('row','Гребок',3,p('lean_back',angle=16),p('curl',H,76),p('fist',H),p('wrist_turn',H))
recipe('sprint','Спринт на месте',2,p('run',steps=7,stride=.61),p('fist',H,45),p('bow',angle=8))
recipe('march','Маршировать',4,p('walk',steps=7,stride=.35),p('fist',H),p('look_left',angle=34,begin=.45))
