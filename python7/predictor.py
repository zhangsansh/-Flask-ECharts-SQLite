# -*- coding: utf-8 -*-
"""房价预测模型（基于历史数据的回归）"""
import os
import numpy as np
from PIL import Image

_model = None
_city_map = {}


def _train_or_load():
    global _model, _city_map
    if _model is not None:
        return _model, _city_map
    try:
        from sklearn.ensemble import GradientBoostingRegressor
        from sklearn.preprocessing import LabelEncoder
        import database as db

        rows = db.export_housing_rows()
        if len(rows) < 10:
            _model = "fallback"
            return _model, _city_map

        cities = [r.get("city") or "未知" for r in rows]
        le = LabelEncoder()
        city_enc = le.fit_transform(cities)
        _city_map = {c: int(i) for c, i in zip(le.classes_, le.transform(le.classes_))}

        X = np.array(
            [
                [
                    float(r.get("area") or 80),
                    float(r.get("rooms") or 2),
                    float(r.get("floor") or 5),
                    float(r.get("build_year") or 2010),
                    float(city_enc[i]),
                    float(r.get("congestion") or 50),
                ]
                for i, r in enumerate(rows)
            ]
        )
        y = np.array([float(r.get("price") or 0) for r in rows])
        model = GradientBoostingRegressor(n_estimators=80, max_depth=3, random_state=42)
        model.fit(X, y)
        _model = model
        return _model, _city_map
    except Exception:
        _model = "fallback"
        return _model, _city_map


def predict_price(area, rooms, floor, build_year, city="北京市", congestion=50):
    model, city_map = _train_or_load()
    city_idx = city_map.get(city, 0)
    if model == "fallback" or model is None:
        base = 45000
        year_factor = 1 + (build_year - 2000) * 0.008
        room_factor = 1 + (rooms - 2) * 0.05
        floor_factor = 1 + max(0, floor - 6) * 0.01
        cong_factor = 1 - (congestion - 50) * 0.001
        return round(area * base * year_factor * room_factor * floor_factor * cong_factor, 0)

    X = np.array([[float(area), float(rooms), float(floor), float(build_year), float(city_idx), float(congestion)]])
    pred = float(model.predict(X)[0])
    return round(max(pred, 10000), 0)


def predict_from_image(image_path, area=90, rooms=3, floor=10, build_year=2015, city="北京市"):
    """根据图片亮度/色彩启发式调整预测（演示用）"""
    congestion = 50
    try:
        img = Image.open(image_path).convert("RGB").resize((64, 64))
        arr = np.array(img).astype(float)
        brightness = arr.mean()
        # 偏暗 -> 拥堵偏高；偏亮 -> 偏低
        congestion = int(np.clip(100 - brightness / 2.55, 10, 95))
        # 暖色调略提价
        r, g, b = arr[:, :, 0].mean(), arr[:, :, 1].mean(), arr[:, :, 2].mean()
        warm = (r - b) / 255.0
        price = predict_price(area, rooms, floor, build_year, city, congestion)
        price = round(price * (1 + warm * 0.08), 0)
        return price, congestion
    except Exception:
        return predict_price(area, rooms, floor, build_year, city, congestion), congestion


def reset_model():
    global _model, _city_map
    _model = None
    _city_map = {}