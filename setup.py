from setuptools import setup

setup(
    name="deadline_last_drive",
    version="1.0.0",
    options={"build_apps": {
        "application_id": "com.greydistrict.deadline",
        "android_version_code": 1,
        "android_app_category": "game",
        "icons": {"*": "assets/icon.png"},
        "platforms": ["android"],
        "android_abis": ["arm64-v8a"],
        "gui_apps": {"deadline_last_drive": "main.py"},
        "include_patterns": ["assets/**/*.ttf", "assets/**/*.wav", "assets/**/*.txt"],
        "plugins": ["pandagles2", "p3openal_audio"],
        "include_modules": {"*": ["numpy", "numpy.*"]},
    }},
)
