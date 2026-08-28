# -*- coding: utf-8 -*-
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
DB_PATH = os.path.join(DATA_DIR, "housing.db")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "housing-viz-secret-key-2024")
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{DB_PATH}"
    DATABASE = DB_PATH
    UPLOAD_FOLDER = UPLOAD_DIR
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    PERMANENT_SESSION_LIFETIME = 86400

    # 默认主题（房屋/房产风格）
    DEFAULT_THEME = {
        "bg_primary": "#0a1628",
        "bg_secondary": "#12253f",
        "accent": "#c9a227",
        "accent2": "#3d8bfd",
        "text": "#e8eef7",
        "text_muted": "#8fa3bf",
        "card_bg": "rgba(18, 37, 63, 0.72)",
        "border": "rgba(201, 162, 39, 0.35)",
        "font_family": "'Noto Sans SC', 'Segoe UI', sans-serif",
        "chart_theme": "dark",
        "map_theme": "housing",
    }