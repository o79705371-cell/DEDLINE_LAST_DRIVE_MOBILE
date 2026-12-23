"""Глобальные константы и настройки по умолчанию для Street Rush."""
import sys
import copy
import os
from pathlib import Path

APP_NAME = "DEADLINE: LAST DRIVE"
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
IS_ANDROID = sys.platform == "android" or "ANDROID_ROOT" in os.environ
if IS_ANDROID:
    from panda3d.core import Filename
    SAVE_DIR = Path(Filename.getUserAppdataDirectory().toOsSpecific()) / "street_rush"
else:
    SAVE_DIR = Path.home() / ".street_rush"

# ---------------------------------------------------------------- физика
PHYS_DT = 1.0 / 90.0          # фиксированный шаг физики
MAX_FRAME_DT = 0.1            # ограничение dt кадра
G = 9.81

# ---------------------------------------------------------------- город
# Ось проспекта — вдоль Y. Движение правостороннее: по +Y едут по X>0.
CITY_HALF_LENGTH = 800.0      # проспект тянется от -800 до +800 по Y
CITY_HALF_WIDTH = 170.0       # поперечные улицы тянутся до x = +-170
STREET_SPACING = 220.0
STREET_Y = [k * STREET_SPACING for k in range(-3, 4)]   # 7 поперечных улиц
STREET_HALF_W = 7.0
AVENUE_HALF_W = 12.3
MEDIAN_HALF_W = 1.5
LANE_W = 3.6
LANES_PER_DIR = 3
CURB_H = 0.15
SIDEWALK_W = 4.5
BUILD_LINE_X = AVENUE_HALF_W + SIDEWALK_W + 0.7   # 17.5
RING_DEPTH = 34.0             # глубина кольца зданий по периметру города
MEDIAN_GAP = 12.0             # расстояние от оси перекрёстка до конца газона


def lane_center(direction, idx):
    """X-координата центра полосы. direction=+1 (едут к +Y) или -1."""
    return direction * (MEDIAN_HALF_W + LANE_W * (idx + 0.5))


def block_ranges():
    """Список кварталов вдоль проспекта: (индекс, y_от, y_до)."""
    edges = [-CITY_HALF_LENGTH]
    for sy in STREET_Y:
        edges.append(sy - STREET_HALF_W)
        edges.append(sy + STREET_HALF_W)
    edges.append(CITY_HALF_LENGTH)
    blocks = []
    for j in range(len(STREET_Y) + 1):
        blocks.append((j, edges[2 * j], edges[2 * j + 1]))
    return blocks


# ---------------------------------------------------------------- настройки
DEFAULT_SETTINGS = {
    "resolution": [1600, 900],
    "fullscreen": False,
    "language": "en",
    "shadows": "medium",          # off / low / medium / high
    "draw_distance": 900,
    "antialias": True,
    "traffic": 18,
    "time_of_day": "night",         # morning / day / sunset
    "fov": 70,
    "mouse_sensitivity": 0.12,
    "invert_y": False,
    "show_hints": True,
    "music_volume": 0.6,
    "sfx_volume": 0.8,
    "difficulty": "normal",       # easy / normal / hard / nightmare
    "camera_shake": True,
    "vsync": True,
    "intro_seen": False,
    "keys": {
        "throttle": "w",
        "brake": "s",
        "left": "a",
        "right": "d",
        "handbrake": "space",
        "reset": "r",
        "camera": "c",
        "boost": "q",
    },
    "stats": {"best_speed": 0.0, "distance_km": 0.0, "play_time": 0.0,
              "collisions": 0},
    "career": {"money": 0, "kills": 0, "destroyed": 0, "level": 0, "best_level": 0,
               "runs": 0, "cars": {}, "story_seen": 0, "finished": False, "new_car_pending": False},
}


def default_settings():
    return copy.deepcopy(DEFAULT_SETTINGS)


SHADOW_RES = {"off": 0, "low": 1024, "medium": 2048, "high": 4096}
RESOLUTIONS = [(1280, 720), (1600, 900), (1920, 1080), (2560, 1440)]
TIMES_OF_DAY = ["morning", "day", "sunset"]

# ---------------------------------------------------------------- шрифт
_FONT_CANDIDATES = [
    ASSETS_DIR / "fonts" / "font.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/gnu-free/FreeSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def _embedded_font_path():
    """Распаковывает встроенный шрифт в ~/.street_rush/fonts (если нужно) и возвращает путь."""
    try:
        target = SAVE_DIR / "fonts" / "FiraSans-SemiBold-subset.ttf"
        if not target.exists() or target.stat().st_size < 1000:
            import base64
            import zlib
            from systems.embedded_font import DATA
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zlib.decompress(base64.b64decode(DATA)))
        return str(target)
    except Exception as exc:                      # noqa: BLE001
        print("Встроенный шрифт недоступен:", exc)
        return None


def find_font_paths():
    """Все подходящие шрифты по порядку предпочтения: папка assets, встроенный, системные."""
    out = []
    first = str(_FONT_CANDIDATES[0])
    if os.path.exists(first):
        out.append(first)
    emb = _embedded_font_path()
    if emb:
        out.append(emb)
    for p in _FONT_CANDIDATES[1:]:
        if os.path.exists(str(p)):
            out.append(str(p))
    return out


def find_font_path():
    """Путь к TTF-шрифту с кириллицей или None."""
    paths = find_font_paths()
    return paths[0] if paths else None


CYRILLIC_OK = True   # main.py выставляет False, если шрифт не найден

_TR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


LANGUAGE = "en"
LANGUAGES = [("en", "English"), ("pl", "Polski")]

_TRANSLATIONS = {
    "uk": {},
    "en": {
        "ПОСЛЕДНЯЯ ДОРОГА. НИКАКИХ ПРАВИЛ.": "THE LAST ROAD. NO RULES.",
        "Играть": "Play", "Гараж и улучшения": "Garage & upgrades", "Настройки графики": "Graphics settings",
        "Настройки управления": "Controls", "Выход": "Quit", "ПАУЗА": "PAUSED", "Продолжить": "Resume",
        "В главное меню": "Main menu", "Выход из игры": "Quit game", "НАСТРОЙКИ ГРАФИКИ": "GRAPHICS SETTINGS",
        "Разрешение": "Resolution", "Режим экрана": "Display mode", "Окно": "Window", "Полный экран": "Fullscreen",
        "Тени": "Shadows", "Низкие": "Low", "Средние": "Medium", "Высокие": "High", "Выкл": "Off", "Вкл": "On",
        "Сглаживание (с перезапуском)": "Anti-aliasing (restart required)", "Время суток": "Time of day",
        "Утро": "Morning", "День": "Day", "Закат": "Sunset", "Дальность прорисовки": "Draw distance",
        "Плотность трафика": "Traffic density", "Угол обзора (FOV)": "Field of view (FOV)",
        "Применить и назад": "Apply & back", "НАСТРОЙКИ УПРАВЛЕНИЯ": "CONTROL SETTINGS", "Газ": "Accelerate",
        "Тормоз / назад": "Brake / reverse", "Руль влево": "Steer left", "Руль вправо": "Steer right",
        "Ручной тормоз": "Handbrake", "Рестарт машины": "Reset car", "Смена камеры": "Change camera",
        "Чувствительность мыши": "Mouse sensitivity", "Инверсия мыши по Y": "Invert mouse Y",
        "Подсказки управления": "Control hints", "Показывать": "Show", "Скрыть": "Hide", "По умолчанию": "Defaults",
        "Назад": "Back", "ESC — пауза (не меняется)": "ESC — pause (fixed)", "ПРОБЕЛ": "SPACE", "Нажмите новую клавишу (ESC — отмена)": "Press a new key (ESC to cancel)",
        "ГАРАЖ ВЫЖИВШЕГО": "SURVIVOR'S GARAGE", "ДЕНЬГИ: %d $": "CASH: %d $", "Уровни: ": "Levels: ",
        "двигатель": "engine", "броня": "armor", "бампер": "ram", "турель": "turret",
        "Двигатель: больше мощности": "Engine: more power", "Бронепластины: меньше урона": "Armor plates: less damage",
        "Усиленный бампер: таран": "Reinforced ram bumper", "Автотурель на крыше": "Roof-mounted auto turret",
        "ЗАГРУЗКА": "LOADING", "км/ч": "km/h", "ПОВРЕЖДЕНИЯ": "DAMAGE", "газ": "accelerate",
        "тормоз / задний ход": "brake / reverse", "руль": "steering", "ручной тормоз": "handbrake",
        "камера": "camera", "рестарт": "reset", "пауза": "pause", "Мышь — обзор, колесо — дистанция": "Mouse — look, wheel — zoom",
        "скрыть подсказки": "hide hints", "КУЗОВ: %d%%   БРОНЯ: %d   ДЕНЬГИ: %d $\nЗАРАЖЁННЫЕ: %d   РАССТОЯНИЕ: %.0f м": "HULL: %d%%   ARMOR: %d   CASH: %d $\nINFECTED: %d   DISTANCE: %.0f m",
        "СТОЛКНОВЕНИЕ!": "COLLISION!", "ГЛАВА I — ПОСЛЕДНИЙ ВЫЕЗД": "CHAPTER I — THE LAST RUN", "ГЛАВА II — КРАСНАЯ ЗОНА": "CHAPTER II — THE RED ZONE", "ГЛАВА III — МЁРТВОЕ ШОССЕ": "CHAPTER III — THE DEAD HIGHWAY", "ГЛАВА IV — ЗА ГОРИЗОНТОМ": "CHAPTER IV — BEYOND THE HORIZON",
        "Рекорд скорости: %d км/ч   Пройдено: %.1f км": "Top speed: %d km/h   Distance: %.1f km",
        "Настройки языка": "Language settings", "Язык": "Language",
    },
    "pl": {
        "ПОСЛЕДНЯЯ ДОРОГА. НИКАКИХ ПРАВИЛ.": "OSTATNIA DROGA. ŻADNYCH ZASAD.",
        "Играть": "Graj", "Гараж и улучшения": "Garaż i ulepszenia", "Настройки графики": "Ustawienia grafiki",
        "Настройки управления": "Sterowanie", "Выход": "Wyjdź", "ПАУЗА": "PAUZA", "Продолжить": "Wznów",
        "В главное меню": "Menu główne", "Выход из игры": "Zakończ grę", "НАСТРОЙКИ ГРАФИКИ": "USTAWIENIA GRAFIKI",
        "Разрешение": "Rozdzielczość", "Режим экрана": "Tryb ekranu", "Окно": "Okno", "Полный экран": "Pełny ekran",
        "Тени": "Cienie", "Низкие": "Niskie", "Средние": "Średnie", "Высокие": "Wysokie", "Выкл": "Wył.", "Вкл": "Wł.",
        "Сглаживание (с перезапуском)": "Wygładzanie (wymaga restartu)", "Время суток": "Pora dnia",
        "Утро": "Rano", "День": "Dzień", "Закат": "Zachód słońca", "Дальность прорисовки": "Zasięg rysowania",
        "Плотность трафика": "Natężenie ruchu", "Угол обзора (FOV)": "Pole widzenia (FOV)",
        "Применить и назад": "Zastosuj i wróć", "НАСТРОЙКИ УПРАВЛЕНИЯ": "USTAWIENIA STEROWANIA", "Газ": "Gaz",
        "Тормоз / назад": "Hamulec / wstecz", "Руль влево": "Skręt w lewo", "Руль вправо": "Skręt w prawo",
        "Ручной тормоз": "Hamulec ręczny", "Рестарт машины": "Reset samochodu", "Смена камеры": "Zmiana kamery",
        "Чувствительность мыши": "Czułość myszy", "Инверсия мыши по Y": "Odwrócenie osi Y myszy",
        "Подсказки управления": "Podpowiedzi sterowania", "Показывать": "Pokaż", "Скрыть": "Ukryj", "По умолчанию": "Domyślne",
        "Назад": "Wstecz", "ESC — пауза (не меняется)": "ESC — pauza (bez zmian)", "ПРОБЕЛ": "SPACJA", "Нажмите новую клавишу (ESC — отмена)": "Naciśnij nowy klawisz (ESC — anuluj)",
        "ГАРАЖ ВЫЖИВШЕГО": "GARAŻ OCALAŁEGO", "ДЕНЬГИ: %d $": "GOTÓWKA: %d $", "Уровни: ": "Poziomy: ",
        "двигатель": "silnik", "броня": "pancerz", "бампер": "zderzak", "турель": "wieżyczka",
        "Двигатель: больше мощности": "Silnik: większa moc", "Бронепластины: меньше урона": "Płyty pancerne: mniej obrażeń",
        "Усиленный бампер: таран": "Wzmocniony zderzak", "Автотурель на крыше": "Automatyczna wieżyczka na dachu",
        "ЗАГРУЗКА": "ŁADOWANIE", "км/ч": "km/h", "ПОВРЕЖДЕНИЯ": "USZKODZENIA", "газ": "gaz",
        "тормоз / задний ход": "hamulec / wstecz", "руль": "kierownica", "ручной тормоз": "hamulec ręczny",
        "камера": "kamera", "рестарт": "reset", "пауза": "pauza", "Мышь — обзор, колесо — дистанция": "Mysz — rozglądanie, kółko — zoom",
        "скрыть подсказки": "ukryj podpowiedzi", "КУЗОВ: %d%%   БРОНЯ: %d   ДЕНЬГИ: %d $\nЗАРАЖЁННЫЕ: %d   РАССТОЯНИЕ: %.0f м": "KAROSERIA: %d%%   PANCERZ: %d   GOTÓWKA: %d $\nZARAŻENI: %d   DYSTANS: %.0f m",
        "СТОЛКНОВЕНИЕ!": "KOLIZJA!", "ГЛАВА I — ПОСЛЕДНИЙ ВЫЕЗД": "ROZDZIAŁ I — OSTATNI PRZEJAZD", "ГЛАВА II — КРАСНАЯ ЗОНА": "ROZDZIAŁ II — CZERWONA STREFA", "ГЛАВА III — МЁРТВОЕ ШОССЕ": "ROZDZIAŁ III — MARTWA AUTOSTRADA", "ГЛАВА IV — ЗА ГОРИЗОНТОМ": "ROZDZIAŁ IV — ZA HORYZONTEM",
        "Рекорд скорости: %d км/ч   Пройдено: %.1f км": "Rekord prędkości: %d km/h   Dystans: %.1f km",
        "Настройки языка": "Ustawienia języka", "Язык": "Język",
    }
}


def T(text):
    """Translate UI text using the currently selected game language."""
    lang = LANGUAGE if LANGUAGE in ("en", "pl") else "en"
    if lang == "ru":
        result = text
    else:
        result = _TRANSLATIONS.get(lang, {}).get(text, text)
    if not CYRILLIC_OK and lang in ("ru", "uk"):
        out = []
        for ch in result:
            low = ch.lower()
            if low in _TR:
                t = _TR[low]
                out.append(t.upper() if ch != low else t)
            else:
                out.append(ch)
        return "".join(out)
    return result


_KEY_NAMES = {
    "space": "ПРОБЕЛ", "arrow_left": "←", "arrow_right": "→", "arrow_up": "↑",
    "arrow_down": "↓", "lshift": "L-SHIFT", "rshift": "R-SHIFT",
    "lcontrol": "L-CTRL", "rcontrol": "R-CTRL", "tab": "TAB", "enter": "ENTER",
    "escape": "ESC", "backspace": "BACKSPACE",
}


def key_label(name):
    """Читаемое название клавиши для интерфейса."""
    return T(_KEY_NAMES.get(name, name.upper()))


def TR(ru, en, uk=None, pl=None):
    """Текст на выбранном языке. Для uk без перевода берётся русский, для pl — английский."""
    lang = LANGUAGE if LANGUAGE in ("en", "pl") else "en"
    if lang == "en":
        out = en
    elif lang == "uk":
        out = uk or ru
    elif lang == "pl":
        out = pl or en
    else:
        out = ru
    if not CYRILLIC_OK and lang in ("ru", "uk"):
        res = []
        for ch in out:
            low = ch.lower()
            if low in _TR:
                t = _TR[low]
                res.append(t.upper() if ch != low else t)
            else:
                res.append(ch)
        return "".join(res)
    return out

# --- переводы для DEADLINE: LAST DRIVE (HUD, события, меню)
_NEW = [
    # ru, en, uk, pl
    ("КУЗОВ", "HULL", "KAROSERIA"), ("ТОПЛИВО", "FUEL", "PALIWO"),
    ("УСКОРИТЕЛЬ", "BOOST", "DOPALACZ"), ("ПАТРОНЫ", "AMMO", "AMUNICJA"),
    ("НЕТ ТОПЛИВА!", "OUT OF FUEL!", "BRAK PALIWA!"),
    ("МАЛО ТОПЛИВА", "LOW FUEL", "MAŁO PALIWA"),
    ("МОТОР УБИТ", "ENGINE DEAD", "SILNIK PADŁ"),
    ("ускоритель", "booster", "dopalacz"),
    ("ДЕНЬГИ: %d $   ЗАРАЖЁННЫЕ: %d%s", "MONEY: %d $   INFECTED: %d%s",
     "PIENIĄDZE: %d $   ZARAŻENI: %d%s"),
    ("Сумерки", "Dusk", "Zmierzch"), ("Ночь", "Night", "Noc"),
    ("Рассвет", "Dawn", "Świt"), ("Продолжить кампанию", "Continue campaign",
                                              "Kontynuuj kampanię"),
    ("Ускоритель", "Booster", "Dopalacz"),
    ("км", "km", "km"), ("НЕТ ПАТРОНОВ!", "NO AMMO!", "BRAK AMUNICJI!"),
    ("ПУСТО", "EMPTY", "PUSTO"),
    ("м", "m", "m"),
    ("Прокладка шоссе…", "Building the highway…", "Układanie autostrady…"),
    ("Освещение…", "Lighting…", "Oświetlenie…"),
    ("Подготовка заражённого шоссе…", "Preparing the infected highway…",
     "Przygotowanie zarażonej autostrady…"),
    ("Готово", "Done", "Gotowe"),
    ("Не удалось запустить игру: %s\nПодробности в deadline_error.log",
     "Could not start the game: %s\nDetails in deadline_error.log",
     "Nie udało się uruchomić gry: %s\nSzczegóły w deadline_error.log"),
    ("Сумерки", "Dusk", "Zmierzch"),
]
for _ru, _en, _pl in _NEW:
    _TRANSLATIONS["en"][_ru] = _en
    _TRANSLATIONS["pl"][_ru] = _pl

# события заезда (строки из survival_world)
EVENTS = {
    "МАШИНА СЛОМАНА!": ("CAR WRECKED!", "SAMOCHÓD ZNISZCZONY!"),
    "ТОПЛИВО КОНЧИЛОСЬ!": ("OUT OF FUEL!", "SKOŃCZYŁO SIĘ PALIWO!"),
    "ТОПЛИВО +9 Л": ("FUEL +9 L", "PALIWO +9 L"),
    "ЗАПЧАСТИ +15 $": ("SCRAP +15 $", "CZĘŚCI +15 $"),
    "РЕМОНТ +30%": ("REPAIR +30%", "NAPRAWA +30%"),
    "ФИНИШ! МОТОР СДОХ": ("FINISH! ENGINE DIED", "META! SILNIK PADŁ"),
    "ОНИ ИДУТ...": ("THEY ARE COMING...", "IDĄ..."),
    "ПАТРОНЫ КОНЧИЛИСЬ!": ("OUT OF AMMO!", "BRAK AMUNICJI!"),
    "ВОПЛЬ! ЗАРАЖЁННЫЕ ЯРОСТНЕЕ": ("SCREAM! THE INFECTED ARE ENRAGED", "WRZASK! ZARAŻENI SĄ WŚCIEKLI"),
    "ГОРИМ!": ("ON FIRE!", "PŁONIEMY!"),
    "ВОДИТЕЛЬ ВЫБИРАЕТСЯ ИЗ МАШИНЫ": ("THE DRIVER CLIMBS OUT", "KIEROWCA WYSIADA"),
    "МОТОР ПОГИБ. ПОРА ИСКАТЬ НОВУЮ МАШИНУ": ("THE ENGINE IS DEAD. TIME TO FIND A NEW CAR", "SILNIK PADŁ. CZAS SZUKAĆ NOWEGO AUTA"),
    "МАШИНА ВОЗВРАЩЕНА НА ДОРОГУ": ("CAR PUT BACK ON THE ROAD",
                                     "SAMOCHÓD WRÓCIŁ NA DROGĘ"),
}


def EV(text):
    """Перевод строки события заезда (поддерживает шаблоны вида 'ПАТРОНЫ +N', 'ПОЛЁТ x с')."""
    lang = LANGUAGE if LANGUAGE in ("en", "pl") else "en"
    if lang == "ru":
        return text
    idx = {"en": 0, "uk": {}, "pl": 2}[lang]
    if text in EVENTS:
        return EVENTS[text][idx]
    for ru, tr in (("ПАТРОНЫ", ("AMMO", "AMUNICJA")), ("ПОЛЁТ", ("AIR TIME", "LOT")),
                   ("ПРЕПЯТСТВИЕ", ("OBSTACLE", "PRZESZKODA"))):
        if text.startswith(ru):
            return tr[idx] + text[len(ru):]
    return text

_TRANSLATIONS["en"]["КОСНИТЕСЬ — пропустить"] = "TAP — skip"
_TRANSLATIONS["pl"]["КОСНИТЕСЬ — пропустить"] = "DOTKNIJ — pomiń"
