"""Данные кампании: машины, улучшения, уровни, зомби, экономика. Без Panda3D."""
from config import TR

MAX_LEVEL = 8
FUEL_PER_M = 0.0035         # л/м при обычной езде (3.5 л/км)
STARTER_MONEY = 100         # сколько остаётся после покупки новой машины
NEW_CAR_TAKE = 1.0          # доля денег, которую забирают за новую машину при переходе на следующий уровень
# урон турели по уровням; на максимуме (125) убивает любого, кто слабее громилы, одной пулей
TURRET_DMG = [10, 16, 24, 34, 46, 62, 85, 125]

DIFFICULTY = {
    #            зомби  урон  топливо деньги
    "easy":      dict(zombie=0.70, damage=0.75, fuel=0.85, money=0.85),
    "normal":    dict(zombie=1.00, damage=1.00, fuel=1.00, money=1.00),
    "hard":      dict(zombie=1.35, damage=1.25, fuel=1.15, money=1.25),
    "nightmare": dict(zombie=1.80, damage=1.60, fuel=1.30, money=1.60),
}
DIFFICULTY_ORDER = ["easy", "normal", "hard", "nightmare"]


def difficulty_label(key):
    return {"easy": TR("Лёгкая", "Easy", None, "Łatwy"),
            "normal": TR("Нормальная", "Normal", None, "Normalny"),
            "hard": TR("Тяжёлая", "Hard", None, "Trudny"),
            "nightmare": TR("Кошмар", "Nightmare", None, "Koszmar")}[key]


# ----------------------------------------------------------------- машины
# kind — модель (vehicles/car.py), kit — набор деталей кузова (vehicles/bodykits.py).
# hp — прочность, tank — литров, power/grip — множители.
def _c(id, kind, color, hp, tank, power, grip, ru, en, dru, den, kit=None):
    return dict(id=id, kind=kind, color=color, hp=hp, tank=tank, power=power, grip=grip, kit=kit,
                name=(ru, en), desc=(dru, den))


CARS = [
    _c("hatch", "hatch", (0.55, 0.50, 0.30), 70, 16, 0.95, 0.95,
       "Старая «Жучка»", "Old Beetle-Hatch",
       "Ржавая малолитражка. Всё, что осталось на парковке.", "A rusty hatchback. All that was left in the parking lot."),
    _c("sedan", "sedan", (0.18, 0.28, 0.42), 95, 24, 1.0, 1.0,
       "Служебный седан", "Service Sedan",
       "Бывшая машина администрации. Надёжный, но тяжёлый.", "Former city-hall car. Reliable but heavy."),
    _c("taxi", "sedan", (0.90, 0.72, 0.08), 90, 28, 1.05, 1.02,
       "Такси «Шашечки»", "Checker Cab",
       "Водитель сбежал, ключи остались. Бак почти полный.", "The driver ran, the keys stayed. Tank almost full.", kit="taxi"),
    _c("van", "van", (0.72, 0.70, 0.62), 150, 40, 0.9, 0.88,
       "Фургон «Грузчик»", "Cargo Van",
       "Огромный бак и толстый кузов. Разгоняется как кирпич.", "Huge tank and a thick body. Accelerates like a brick."),
    _c("pickup", "pickup", (0.30, 0.36, 0.20), 135, 46, 1.05, 1.0,
       "Пикап фермера", "Farmer's Pickup",
       "Ему много лет, но он не боится бездорожья.", "Old, but not afraid of rough roads.", kit="pickup"),
    _c("suv", "suv", (0.16, 0.22, 0.16), 190, 48, 1.1, 1.05,
       "Армейский внедорожник", "Army SUV",
       "Бронированный и злой. Любит таранить.", "Armoured and angry. Loves ramming."),
    _c("ambulance", "van", (0.92, 0.92, 0.94), 170, 44, 0.95, 0.92,
       "Скорая помощь", "Ambulance",
       "Мигалка ещё работает. Зомби бегут на неё как мотыльки.", "The siren light still works. Zombies flock to it.", kit="ambulance"),
    _c("police", "suv", (0.10, 0.14, 0.30), 200, 50, 1.2, 1.1,
       "Полицейский интерцептор", "Police Interceptor",
       "Форсированный мотор и решётка на бампере.", "Tuned engine and a push bar.", kit="police"),
    _c("firetruck", "truck", (0.75, 0.05, 0.05), 330, 90, 0.8, 0.85,
       "Пожарная машина", "Fire Truck",
       "Тяжёлая, шумная, почти неубиваемая.", "Heavy, loud, almost unkillable.", kit="firetruck"),
    _c("armored", "van", (0.22, 0.24, 0.27), 300, 60, 1.0, 0.95,
       "Инкассаторский бронеавто", "Armored Truck",
       "Стальные листы, узкие бойницы. Едет как танк.", "Steel plates, narrow slits. Drives like a tank.", kit="armored"),
    _c("kamaz", "truck", (0.80, 0.45, 0.08), 420, 120, 0.95, 0.9,
       "КамАЗ", "KAMAZ Truck",
       "Многотонный монстр. Ломает всё на пути.", "A multi-ton monster. Breaks everything in its path.", kit="kamaz"),
    _c("sport", "sport", (0.70, 0.07, 0.08), 170, 44, 1.35, 1.2,
       "Красная стрела", "Red Arrow",
       "Последний шанс. Быстрая, как сама смерть.", "The last chance. Fast as death itself."),
]

# ----------------------------------------------------------------- улучшения
# key, имя, описание, базовая цена
UPGRADES = [
    ("engine",
     ("Двигатель", "Engine", None, "Silnik"),
     ("Больше мощности. Мотор растёт и вылезает из капота.", "More power. The motor grows through the hood.",
      None, "Więcej mocy. Silnik rośnie i wystaje spod maski."), 120),
    ("tires",
     ("Шины", "Tires", None, "Opony"),
     ("Лучше сцепление; колёса становятся шире и крупнее.", "Better grip; wheels get wider and bigger.",
      None, "Lepsza przyczepność; koła stają się szersze i większe."), 90),
    ("suspension",
     ("Подвеска", "Suspension", None, "Zawieszenie"),
     ("Мягче посадка после трамплинов, меньше урона при ударах.", "Softer landings, less impact damage.",
      None, "Łagodniejsze lądowania i mniej obrażeń od uderzeń."), 100),
    ("fuel",
     ("Топливный бак", "Fuel tank", None, "Zbiornik paliwa"),
     ("Больше топлива на заезд. На максимуме хватает на весь уровень.", "More fuel per run. At maximum it lasts the whole level.",
      None, "Więcej paliwa na przejazd. Na maksimum starcza na cały poziom."), 110),
    ("booster",
     ("Реактивный ускоритель", "Jet booster", None, "Dopalacz odrzutowy"),
     ("Клавиша Q, работает и в воздухе. Ёмкость и тяга растут. Не вечный!", "Key Q, works in the air too. Capacity and thrust grow. Not infinite!",
      None, "Klawisz Q, działa też w powietrzu. Pojemność i ciąg rosną. Nie jest wieczny!"), 220),
    ("armor",
     ("Броня", "Armor", None, "Pancerz"),
     ("Меньше урона. Шипы → лезвия → вращающиеся пилы.", "Less damage. Spikes → blades → spinning saws.",
      None, "Mniej obrażeń. Kolce → ostrza → wirujące piły."), 130),
    ("ram",
     ("Таран", "Ram bumper", None, "Taran"),
     ("Сносит зомби и обломки, меньше потеря скорости.", "Smashes zombies and wrecks, less speed loss.",
      None, "Rozbija zombie i wraki, mniejsza utrata prędkości."), 100),
    ("turret",
     ("Турель", "Turret", None, "Wieżyczka"),
     ("Ограниченные патроны, дальность и урон. На максимуме убивает всех слабее громилы с одного выстрела.",
      "Limited ammo, range and damage. At maximum it kills everything weaker than a brute in one shot.",
      None,
      "Ograniczona amunicja, zasięg i obrażenia. Na maksimum zabija wszystko słabsze od osiłka jednym strzałem."), 240),
    ("hull",
     ("Кузов", "Hull", None, "Karoseria"),
     ("Больше прочности. Ремонт между заездами бесплатный.", "More durability. Repairs between runs are free.",
      None, "Większa wytrzymałość. Naprawy między przejazdami są darmowe."), 100),
    ("lights",
     ("Фары и радар", "Lights & radar", None, "Reflektory i radar"),
     ("Дальность света и подсветка припасов.", "Longer headlights and glowing pickups.",
      None, "Dalszy zasięg świateł i podświetlanie zapasów."), 80),
]
UPGRADE_KEYS = [u[0] for u in UPGRADES]
_UP = {u[0]: u for u in UPGRADES}


def upgrade_name(key):
    return TR(*_UP[key][1])


def upgrade_desc(key):
    return TR(*_UP[key][2])


def upgrade_cost(key, level):
    """Цена следующего уровня (level — текущий)."""
    return int(_UP[key][3] * (1.62 ** level))


PL_CARS = {
    "hatch": ("Stara „Żuczka”", "Zardzewiały hatchback. Wszystko, co zostało na parkingu."),
    "sedan": ("Służbowy sedan", "Dawny samochód urzędu miasta. Niezawodny, ale ciężki."),
    "taxi": ("Taksówka „Szachownica”", "Kierowca uciekł, kluczyki zostały. Bak prawie pełny."),
    "van": ("Furgon „Przewoźnik”", "Ogromny bak i gruba karoseria. Przyspiesza jak cegła."),
    "pickup": ("Pikap farmera", "Stary, ale nie boi się bezdroży."),
    "suv": ("Wojskowa terenówka", "Opancerzony i wściekły. Uwielbia taranować."),
    "ambulance": ("Karetka", "Koguty jeszcze działają. Zombie lecą na nie jak ćmy."),
    "police": ("Policyjny interceptor", "Podkręcony silnik i orurowanie zderzaka."),
    "firetruck": ("Wóz strażacki", "Ciężki, głośny, prawie niezniszczalny."),
    "armored": ("Opancerzony konwojowy", "Stalowe płyty i wąskie strzelnice. Jedzie jak czołg."),
    "kamaz": ("Ciężarówka KAMAZ", "Wielotonowy potwór. Łamie wszystko na drodze."),
    "sport": ("Czerwona strzała", "Ostatnia szansa. Szybka jak sama śmierć."),
}


def car_name(i):
    ru, en = CARS[i]["name"]
    return TR(ru, en, None, PL_CARS[CARS[i]["id"]][0])


def car_desc(i):
    ru, en = CARS[i]["desc"]
    return TR(ru, en, None, PL_CARS[CARS[i]["id"]][1])


ZOMBIE_NAMES = {
    "walker": ("Ходячий", "Walker", None, "Szwendacz"),
    "runner": ("Бегун", "Runner", None, "Biegacz"),
    "brute": ("Громила", "Brute", None, "Osiłek"),
    "bloater": ("Вздутый", "Bloater", None, "Spuchnięty"),
    "spitter": ("Плевальщик", "Spitter", None, "Pluj"),
    "crawler": ("Ползун", "Crawler", None, "Pełzacz"),
    "soldier": ("Солдат", "Soldier", None, "Żołnierz"),
    "screamer": ("Кричащий", "Screamer", None, "Wrzeszczący"),
    "burner": ("Горящий", "Burner", None, "Płonący"),
}


def zombie_name(kind):
    return TR(*ZOMBIE_NAMES[kind])


def car_levels(career, car_idx):
    """Словарь уровней улучшений для машины (создаётся при необходимости)."""
    cars = career.setdefault("cars", {})
    lv = cars.setdefault(CARS[car_idx]["id"], {})
    for k in UPGRADE_KEYS:
        lv[k] = int(lv.get(k, 0))
    return lv


def fuel_needed(level_idx, fuel_mult=1.0):
    """Литров, нужных чтобы гарантированно проехать уровень (самый прожорливый стиль езды + запас)."""
    length = level_length_m(level_idx)
    return length * FUEL_PER_M * 1.2 * fuel_mult * 1.08 + length / 35.0 * 0.01 + 4.0


def compute_stats(car_idx, lv, level_idx=None, fuel_mult=1.0):
    """Итоговые характеристики машины (для мира и гаража).
    Если указан уровень, бак на максимальной прокачке гарантированно вмещает топливо на весь уровень."""
    c = CARS[car_idx]
    armor = lv["armor"]
    tank = c["tank"] + 15.0 * lv["fuel"]
    if level_idx is not None:
        full = max(fuel_needed(level_idx, fuel_mult), c["tank"] + 15.0 * MAX_LEVEL)
        tank = max(tank, c["tank"] + (full - c["tank"]) * lv["fuel"] / MAX_LEVEL)
    return dict(
        hp=c["hp"] * (1 + 0.20 * lv["hull"]),
        tank=tank,
        torque_mul=c["power"] * (1 + 0.11 * lv["engine"]),
        grip=c["grip"] * (1 + 0.04 * lv["tires"]),
        susp=lv["suspension"],
        boost_cap=(50 + 16 * lv["booster"]) if lv["booster"] else 0,
        boost_acc=(9 + 1.8 * lv["booster"]) if lv["booster"] else 0,
        armor=min(0.62, 0.065 * armor),
        blades=armor >= 3,
        saws=armor >= 6,
        ram=lv["ram"],
        turret=lv["turret"],
        ammo=(12 + 4 * lv["turret"]) if lv["turret"] else 0,
        turret_dmg=TURRET_DMG[lv["turret"] - 1] if lv["turret"] else 0,
        turret_range=(16 + 1.6 * lv["turret"]),
        turret_rate=max(0.30, 1.05 - 0.09 * lv["turret"]),
        turret_sure=lv["turret"] >= MAX_LEVEL,
        light=lv["lights"],
    )


# ----------------------------------------------------------------- зомби
# hp, скорость м/с, урон машине, награда, размер, цвет
ZOMBIES = {
    "walker":   dict(hp=30, speed=1.5, dmg=3, reward=12, scale=1.0, color=(0.30, 0.42, 0.25)),
    "runner":   dict(hp=18, speed=6.5, dmg=3, reward=20, scale=0.95, color=(0.50, 0.30, 0.25)),
    "brute":    dict(hp=240, speed=2.4, dmg=15, reward=80, scale=1.7, color=(0.45, 0.16, 0.14)),
    "bloater":  dict(hp=60, speed=1.2, dmg=4, reward=45, scale=1.35, color=(0.42, 0.52, 0.20)),
    "spitter":  dict(hp=35, speed=1.8, dmg=3, reward=40, scale=1.05, color=(0.28, 0.50, 0.42)),
    "crawler":  dict(hp=15, speed=4.6, dmg=2, reward=25, scale=0.8, color=(0.45, 0.40, 0.30)),
    "soldier":  dict(hp=140, speed=2.3, dmg=9, reward=90, scale=1.1, color=(0.30, 0.34, 0.24)),
    "screamer": dict(hp=25, speed=2.0, dmg=2, reward=55, scale=1.0, color=(0.72, 0.70, 0.66)),
    "burner":   dict(hp=45, speed=3.4, dmg=6, reward=60, scale=1.05, color=(0.10, 0.08, 0.07)),
}


# ----------------------------------------------------------------- уровни
def _l(biome, km, fog, density, zombies, ru, en, sru, sen, eru, een):
    i = len(LEVELS)
    return dict(biome=biome, km=km, car=i, fog=fog, density=density, zombies=zombies,
                name=(ru, en), s=(sru, sen), e=(eru, een),
                start=lambda: level_start(i), end=lambda: level_end(i))


LEVELS = []
LEVELS.append(_l("city", 20.25, (0.05, 0.06, 0.11), 0.8, {"walker": 6, "runner": 1, "crawler": 1},
    "Окраина Серого района", "Grey District Outskirts",
    "Шоссе №7 свободно... пока. Доедь до развязки на спальные районы.",
    "Highway 7 is clear... for now. Reach the suburbs junction.",
    "Мотор «Жучки» захлебнулся. Рядом — брошенное такси.",
    "The Beetle's engine gave up. An abandoned taxi stands nearby."))
LEVELS.append(_l("suburb", 29.25, (0.06, 0.05, 0.09), 0.9, {"walker": 5, "runner": 3, "crawler": 2, "bloater": 1},
    "Спальные районы", "Sleeping Districts",
    "Дворы пусты. В окнах мелькают тени.", "The yards are empty. Shadows move in the windows.",
    "Седан сдался у разрушенного квартала. Нужна другая машина.",
    "The sedan died by a ruined block. Find another ride."))
LEVELS.append(_l("industrial", 40.5, (0.07, 0.05, 0.06), 1.0, {"walker": 4, "runner": 3, "bloater": 2, "burner": 2},
    "Промзона", "Industrial Zone",
    "Заводы горят. Заражённые бегут на звук мотора.", "Factories burn. The infected run to the sound of engines.",
    "Такси заглохло у цистерн. Вдалеке виден фургон.", "The taxi stalled by the tanks. A van waits in the distance."))
LEVELS.append(_l("village", 54.0, (0.04, 0.07, 0.07), 1.0, {"walker": 4, "runner": 3, "crawler": 2, "brute": 1, "bloater": 1},
    "Мёртвые деревни", "Dead Villages",
    "Деревни пусты. Что-то огромное ходит между домами.", "The villages are empty. Something huge walks between the houses.",
    "Фургон встал. В сарае стоит старый пикап.", "The van stopped. An old pickup waits in a barn."))
LEVELS.append(_l("forest", 67.5, (0.03, 0.06, 0.05), 1.1, {"walker": 3, "runner": 3, "crawler": 3, "brute": 1, "spitter": 1},
    "Тёмный лес", "Dark Forest",
    "Лес гуще, чем помнилось. Дорога едва видна.", "The forest is thicker than remembered. The road is barely visible.",
    "Пикап застрял. На просеке стоит военный внедорожник.", "The pickup is stuck. A military SUV sits in a clearing."))
LEVELS.append(_l("tunnel", 75.0, (0.05, 0.05, 0.07), 1.1, {"walker": 3, "runner": 4, "bloater": 2, "screamer": 1, "crawler": 2},
    "Туннели", "The Tunnels",
    "Темнота и эхо. Крики разносятся далеко.", "Darkness and echoes. Screams carry far.",
    "Внедорожник встал в конце туннеля. У входа — скорая.", "The SUV died at the tunnel's end. An ambulance waits at the gate."))
LEVELS.append(_l("bridge", 80.0, (0.04, 0.06, 0.09), 1.15, {"walker": 3, "runner": 3, "brute": 2, "spitter": 2, "soldier": 1},
    "Мост над рекой", "Bridge Over the River",
    "Единственный уцелевший мост. Внизу чёрная вода.", "The only surviving bridge. Black water below.",
    "Скорая замолчала. На берегу стоит полицейская машина.", "The ambulance fell silent. A police car waits on the shore."))
LEVELS.append(_l("snow", 85.0, (0.08, 0.09, 0.12), 1.2, {"walker": 3, "runner": 3, "crawler": 2, "brute": 2, "screamer": 1, "soldier": 1},
    "Заснеженный перевал", "Snowy Pass",
    "Метель. Следы на снегу не принадлежат людям.", "A blizzard. The tracks in the snow are not human.",
    "Интерцептор замёрз. В гараже перевала дымит пожарная машина.", "The interceptor froze. A fire truck idles in the pass garage."))
LEVELS.append(_l("wasteland", 90.0, (0.11, 0.07, 0.04), 1.25, {"runner": 4, "burner": 2, "brute": 2, "spitter": 2, "crawler": 2, "bloater": 1},
    "Пустошь", "The Wasteland",
    "Пыль, жара ночью и сгоревшие машины до горизонта.", "Dust, night heat and burned-out cars to the horizon.",
    "Пожарная машина выдохлась. Впереди — броневик из банка.", "The fire truck ran dry. An armored cash truck waits ahead."))
LEVELS.append(_l("base", 95.0, (0.06, 0.08, 0.07), 1.3, {"soldier": 3, "runner": 3, "brute": 2, "screamer": 2, "spitter": 2},
    "Военная база", "Military Base",
    "Прожекторы всё ещё горят. Но никого живого здесь нет.", "The searchlights still burn. But nobody alive remains.",
    "Броневик встал. В ангаре стоит огромный КамАЗ.", "The armored truck stopped. A huge KAMAZ stands in the hangar."))
LEVELS.append(_l("flooded", 100.0, (0.04, 0.07, 0.09), 1.35, {"crawler": 3, "bloater": 3, "spitter": 3, "brute": 2, "burner": 2, "screamer": 1},
    "Затопленный город", "Flooded City",
    "Вода по ступицы. Высотки торчат из неё, как кости.", "Water to the hubs. Towers stick out like bones.",
    "КамАЗ тонет в мазуте. У пристани ждёт красная спортивная.", "The KAMAZ sinks in oil. A red sports car waits by the pier."))
LEVELS.append(_l("port", 110.0, (0.10, 0.05, 0.05), 1.45,
                 {"walker": 2, "runner": 3, "brute": 3, "soldier": 3, "bloater": 2, "spitter": 3, "screamer": 2, "burner": 2},
    "Порт эвакуации", "Evacuation Port",
    "Последний рывок. Корабль уходит на рассвете.", "The final dash. The ship leaves at dawn.",
    "Ты успел. Корабль уходит. Серый район остаётся позади.", "You made it. The ship sails. Grey District is behind you."))

# рассказ перед игрой
def intro_pages():
  return [
    (TR("Три дня назад город замолчал.", "Three days ago the city went silent.",
        None, "Trzy dni temu miasto zamilkło.")),
    (TR("Радио: «Эвакуация — порт на побережье. Единственный путь — шоссе №7.»",
        "Radio: “Evacuation at the coastal port. The only way is Highway 7.”",
        None,
        "Radio: „Ewakuacja w porcie. Jedyna droga to autostrada nr 7.”")),
    (TR("Мосты разрушены. Бензина мало. Заражённые идут на шум.",
        "Bridges are down. Fuel is scarce. The infected follow the noise.",
        None,
        "Mosty zniszczone. Paliwa mało. Zarażeni idą za hałasem.")),
    (TR("Каждая машина умрёт. Каждая даст тебе лишь кусок пути.",
        "Every car will die. Each one gives you only a piece of the road.",
        None,
        "Każdy samochód padnie. Każdy da ci tylko kawałek drogi.")),
    (TR("Заправляй. Прокачивай. Вжимай газ. ЕЗЖАЙ.",
        "Refuel. Upgrade. Floor it. DRIVE.",
        None,
        "Tankuj. Ulepszaj. Dociśnij gaz. JEDŹ.")),
]

def ending():
    return TR("Серый район исчез за кормой. Ты жив. Остальные — нет. Но дорога ещё есть.",
            "Grey District vanished behind the stern. You are alive. The others are not. But the road remains.",
            None,
            "Szary Dystrykt zniknął za rufą. Żyjesz. Reszta nie. Ale droga wciąż jest.")


PL_LEVELS = [
    ("Obrzeża Szarej Dzielnicy", "Autostrada nr 7 jest wolna... na razie. Dojedź do węzła na osiedla.",
     "Silnik „Żuczka” się zadławił. Obok stoi porzucona taksówka."),
    ("Osiedla sypialniane", "Podwórka są puste. W oknach migają cienie.",
     "Sedan poddał się przy zburzonym kwartale. Potrzebny inny samochód."),
    ("Strefa przemysłowa", "Fabryki płoną. Zarażeni biegną na dźwięk silników.",
     "Taksówka zgasła przy cysternach. W oddali stoi furgon."),
    ("Martwe wioski", "Wioski są puste. Coś wielkiego chodzi między domami.",
     "Furgon stanął. W stodole czeka stary pikap."),
    ("Ciemny las", "Las jest gęstszy, niż pamiętałeś. Drogę ledwo widać.",
     "Pikap utknął. Na polanie stoi wojskowy terenówka."),
    ("Tunele", "Ciemność i echo. Krzyki niosą się daleko.",
     "Terenówka stanęła na końcu tunelu. Przy wjeździe czeka karetka."),
    ("Most nad rzeką", "Jedyny ocalały most. Na dole czarna woda.",
     "Karetka zamilkła. Na brzegu czeka radiowóz."),
    ("Zaśnieżona przełęcz", "Zamieć. Ślady na śniegu nie należą do ludzi.",
     "Interceptor zamarzł. W garażu przełęczy dymi wóz strażacki."),
    ("Pustkowie", "Pył, upał w nocy i spalone auta aż po horyzont.",
     "Wóz strażacki się wyczerpał. Dalej czeka pojazd pancerny z banku."),
    ("Baza wojskowa", "Reflektory wciąż świecą. Ale nikogo żywego tu nie ma.",
     "Pojazd pancerny stanął. W hangarze stoi ogromny KAMAZ."),
    ("Zatopione miasto", "Woda po piasty. Wieżowce sterczą z niej jak kości.",
     "KAMAZ tonie w mazucie. Na przystani czeka czerwony sportowy."),
    ("Port ewakuacyjny", "Ostatni zryw. Statek odpływa o świcie.",
     "Zdążyłeś. Statek odpływa. Szary Dystrykt zostaje za rufą."),
]


def level_name(i):
    ru, en = LEVELS[i]["name"]
    return TR(ru, en, None, PL_LEVELS[i][0])


def level_start(i):
    L = LEVELS[i]
    return TR(L["s"][0], L["s"][1], None, PL_LEVELS[i][1])


def level_end(i):
    L = LEVELS[i]
    return TR(L["e"][0], L["e"][1], None, PL_LEVELS[i][2])


def level_length_m(i):
    """Единственный источник длины уровня в метрах (мир, HUD и гараж используют её)."""
    return LEVELS[i]["km"] * 1000.0


def level_index(career):
    return max(0, min(len(LEVELS) - 1, int(career.get("level", 0))))
