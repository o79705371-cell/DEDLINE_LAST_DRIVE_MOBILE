"""Сохранение и загрузка настроек и статистики в JSON."""
import json

import config


def _merge(dst, src):
    """Рекурсивно переносит значения src в dst, сохраняя только известные ключи."""
    for key, value in src.items():
        if key not in dst:
            continue
        if isinstance(dst[key], dict) and isinstance(value, dict):
            if key == "cars":            # свободная структура: машина -> уровни улучшений
                dst[key] = value
            else:
                _merge(dst[key], value)
        elif type(dst[key]) is type(value) or (
                isinstance(dst[key], (int, float)) and isinstance(value, (int, float))
                and not isinstance(value, bool)):
            dst[key] = value
        elif isinstance(dst[key], list) and isinstance(value, list):
            dst[key] = value


def settings_path():
    return config.SAVE_DIR / "settings.json"


def load_settings():
    """Читает настройки; при любой ошибке возвращает значения по умолчанию."""
    settings = config.default_settings()
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            _merge(settings, data)
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    """Пишет настройки на диск. Возвращает True при успехе."""
    try:
        config.SAVE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = settings_path().with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
        tmp.replace(settings_path())
        return True
    except OSError:
        return False


def update_stats(settings, top_speed_kmh=0.0, distance_m=0.0, play_time=0.0,
                 collisions=0):
    """Накапливает статистику игрока."""
    st = settings["stats"]
    st["best_speed"] = max(float(st.get("best_speed", 0.0)), float(top_speed_kmh))
    st["distance_km"] = float(st.get("distance_km", 0.0)) + distance_m / 1000.0
    st["play_time"] = float(st.get("play_time", 0.0)) + play_time
    st["collisions"] = int(st.get("collisions", 0)) + int(collisions)
