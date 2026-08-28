# -*- coding: utf-8 -*-
"""SQLite 数据访问层"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config


def get_connection(db_path=None):
    path = db_path or Config.DATABASE
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db_session(db_path=None):
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    with db_session(db_path) as conn:
        c = conn.cursor()
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                phone TEXT UNIQUE,
                email TEXT,
                role TEXT NOT NULL DEFAULT 'viewer',
                avatar TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS housing_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                country TEXT,
                province TEXT,
                city TEXT,
                district TEXT,
                street TEXT,
                area REAL,
                rooms INTEGER,
                floor INTEGER,
                build_year INTEGER,
                price REAL,
                price_per_sqm REAL,
                congestion INTEGER DEFAULT 0,
                latitude REAL,
                longitude REAL,
                property_type TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS map_regions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                region_code TEXT UNIQUE,
                region_name TEXT,
                parent_code TEXT,
                level TEXT,
                lat REAL,
                lng REAL,
                avg_price REAL,
                congestion INTEGER DEFAULT 0,
                house_count INTEGER DEFAULT 0,
                extra_json TEXT
            );

            CREATE TABLE IF NOT EXISTS system_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE TABLE IF NOT EXISTS theme_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                bg_primary TEXT,
                bg_secondary TEXT,
                accent TEXT,
                accent2 TEXT,
                text_color TEXT,
                text_muted TEXT,
                card_bg TEXT,
                border_color TEXT,
                font_family TEXT,
                chart_theme TEXT,
                map_theme TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS prediction_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                area REAL,
                rooms INTEGER,
                floor INTEGER,
                build_year INTEGER,
                city TEXT,
                predicted_price REAL,
                image_path TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS db_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                db_type TEXT DEFAULT 'sqlite',
                host TEXT,
                port INTEGER,
                database_name TEXT,
                username TEXT,
                password TEXT,
                sqlite_path TEXT
            );

            CREATE TABLE IF NOT EXISTS permissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                category TEXT DEFAULT '功能'
            );

            CREATE TABLE IF NOT EXISTS user_permissions (
                user_id INTEGER NOT NULL,
                permission_code TEXT NOT NULL,
                PRIMARY KEY (user_id, permission_code),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (permission_code) REFERENCES permissions(code) ON DELETE CASCADE
            );
            """
        )

        # 默认管理员
        row = c.execute("SELECT id FROM users WHERE username=?", ("admin",)).fetchone()
        if not row:
            c.execute(
                "INSERT INTO users (username, password_hash, phone, email, role) VALUES (?,?,?,?,?)",
                (
                    "admin",
                    generate_password_hash("admin123"),
                    "13800000000",
                    "admin@housing.local",
                    "admin",
                ),
            )
            c.execute(
                "INSERT INTO users (username, password_hash, phone, email, role) VALUES (?,?,?,?,?)",
                (
                    "analyst",
                    generate_password_hash("analyst123"),
                    "13900000001",
                    "analyst@housing.local",
                    "analyst",
                ),
            )
            c.execute(
                "INSERT INTO users (username, password_hash, phone, email, role) VALUES (?,?,?,?,?)",
                (
                    "viewer",
                    generate_password_hash("viewer123"),
                    "13700000002",
                    "viewer@housing.local",
                    "viewer",
                ),
            )

        # 主题
        theme = c.execute("SELECT id FROM theme_settings WHERE id=1").fetchone()
        if not theme:
            t = Config.DEFAULT_THEME
            c.execute(
                """INSERT INTO theme_settings
                (id, bg_primary, bg_secondary, accent, accent2, text_color, text_muted,
                 card_bg, border_color, font_family, chart_theme, map_theme, updated_at)
                VALUES (1,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    t["bg_primary"],
                    t["bg_secondary"],
                    t["accent"],
                    t["accent2"],
                    t["text"],
                    t["text_muted"],
                    t["card_bg"],
                    t["border"],
                    t["font_family"],
                    t["chart_theme"],
                    t["map_theme"],
                    datetime.now().isoformat(),
                ),
            )

        # DB 配置
        dbc = c.execute("SELECT id FROM db_config WHERE id=1").fetchone()
        if not dbc:
            c.execute(
                "INSERT INTO db_config (id, db_type, sqlite_path, database_name) VALUES (1,?,?,?)",
                ("sqlite", Config.DATABASE, "housing"),
            )

        # 示例房源与地图区域
        count = c.execute("SELECT COUNT(*) AS n FROM housing_data").fetchone()["n"]
        if count == 0:
            seed_sample_data(c)

        region_count = c.execute("SELECT COUNT(*) AS n FROM map_regions").fetchone()["n"]
        if region_count == 0:
            seed_map_regions(c)

    ensure_map_regions_upgraded()
    ensure_permissions()


DEFAULT_PERMISSIONS = [
    ("dashboard_view", "可视化大屏", "查看数据可视化大屏与地图钻取", "页面"),
    ("charts_view", "图表中心", "查看多分页 ECharts 图表", "页面"),
    ("prediction_use", "房价预测", "使用房价预测与图片预测", "页面"),
    ("data_manage", "数据管理", "房源增删改查", "数据"),
    ("data_import", "数据导入", "导入 CSV 房源数据", "数据"),
    ("data_export", "数据导出", "导出 CSV 房源数据", "数据"),
    ("user_manage", "用户管理", "管理用户账号与权限", "系统"),
    ("settings_manage", "系统设置", "数据库连接等系统配置", "系统"),
    ("theme_manage", "主题样式", "修改全站主题样式", "系统"),
]

ROLE_DEFAULT_PERMS = {
    "admin": [p[0] for p in DEFAULT_PERMISSIONS],
    "analyst": [
        "dashboard_view", "charts_view", "prediction_use",
        "data_manage", "data_import", "data_export", "theme_manage",
    ],
    "viewer": ["dashboard_view", "charts_view", "prediction_use"],
}


def ensure_permissions():
    """初始化权限字典，并为已有用户按角色补齐默认权限"""
    with db_session() as conn:
        c = conn.cursor()
        # 兼容旧库：确保表存在
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS permissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                category TEXT DEFAULT '功能'
            );
            CREATE TABLE IF NOT EXISTS user_permissions (
                user_id INTEGER NOT NULL,
                permission_code TEXT NOT NULL,
                PRIMARY KEY (user_id, permission_code)
            );
            """
        )
        for code, name, desc, cat in DEFAULT_PERMISSIONS:
            exist = c.execute("SELECT id FROM permissions WHERE code=?", (code,)).fetchone()
            if not exist:
                c.execute(
                    "INSERT INTO permissions (code, name, description, category) VALUES (?,?,?,?)",
                    (code, name, desc, cat),
                )
            else:
                c.execute(
                    "UPDATE permissions SET name=?, description=?, category=? WHERE code=?",
                    (name, desc, cat, code),
                )

        users = c.execute("SELECT id, role FROM users").fetchall()
        for u in users:
            # admin = 超级管理员，强制写入全部权限
            if u["role"] == "admin":
                c.execute("DELETE FROM user_permissions WHERE user_id=?", (u["id"],))
                for code in ROLE_DEFAULT_PERMS["admin"]:
                    c.execute(
                        "INSERT OR IGNORE INTO user_permissions (user_id, permission_code) VALUES (?,?)",
                        (u["id"], code),
                    )
                continue
            cnt = c.execute(
                "SELECT COUNT(*) AS n FROM user_permissions WHERE user_id=?", (u["id"],)
            ).fetchone()["n"]
            if cnt == 0:
                for code in ROLE_DEFAULT_PERMS.get(u["role"], ROLE_DEFAULT_PERMS["viewer"]):
                    c.execute(
                        "INSERT OR IGNORE INTO user_permissions (user_id, permission_code) VALUES (?,?)",
                        (u["id"], code),
                    )


def list_permissions():
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM permissions ORDER BY category, id"
        ).fetchall()
        return [dict(r) for r in rows]


def get_user_permissions(user_id):
    user = get_user_by_id(user_id)
    # 超级管理员直接返回全部权限码
    if user and user["role"] == "admin":
        return [p[0] for p in DEFAULT_PERMISSIONS]
    with db_session() as conn:
        rows = conn.execute(
            "SELECT permission_code FROM user_permissions WHERE user_id=?",
            (user_id,),
        ).fetchall()
        return [r["permission_code"] for r in rows]


def set_user_permissions(user_id, codes):
    user = get_user_by_id(user_id)
    # 超级管理员权限不可被削减，始终全量
    if user and user["role"] == "admin":
        codes = [p[0] for p in DEFAULT_PERMISSIONS]
    codes = list({c for c in (codes or []) if c})
    with db_session() as conn:
        conn.execute("DELETE FROM user_permissions WHERE user_id=?", (user_id,))
        for code in codes:
            conn.execute(
                "INSERT OR IGNORE INTO user_permissions (user_id, permission_code) VALUES (?,?)",
                (user_id, code),
            )


def user_has_permission(user_id, code):
    user = get_user_by_id(user_id)
    if not user:
        return False
    if user["role"] == "admin":
        return True
    with db_session() as conn:
        row = conn.execute(
            "SELECT 1 FROM user_permissions WHERE user_id=? AND permission_code=?",
            (user_id, code),
        ).fetchone()
        return bool(row)


def list_users_with_permissions():
    users = [dict(u) for u in list_users()]
    for u in users:
        u["permissions"] = get_user_permissions(u["id"])
    return users


def apply_role_default_permissions(user_id, role):
    set_user_permissions(user_id, ROLE_DEFAULT_PERMS.get(role, ROLE_DEFAULT_PERMS["viewer"]))

def seed_sample_data(c):
    import random

    cities = [
        ("中国", "北京", "北京市", "朝阳区", "建国路"),
        ("中国", "北京", "北京市", "海淀区", "中关村大街"),
        ("中国", "上海", "上海市", "浦东新区", "陆家嘴环路"),
        ("中国", "上海", "上海市", "徐汇区", "淮海中路"),
        ("中国", "广东", "广州市", "天河区", "天河路"),
        ("中国", "广东", "深圳市", "南山区", "科技园路"),
        ("中国", "浙江", "杭州市", "西湖区", "文三路"),
        ("中国", "四川", "成都市", "武侯区", "人民南路"),
        ("美国", "加州", "洛杉矶", "好莱坞", "Sunset Blvd"),
        ("美国", "纽约", "纽约市", "曼哈顿", "5th Avenue"),
        ("英国", "英格兰", "伦敦", "西敏寺", "Oxford Street"),
        ("日本", "关东", "东京", "涩谷", "表参道"),
        ("法国", "法兰西岛", "巴黎", "第一区", "香榭丽舍"),
        ("德国", "巴伐利亚", "慕尼黑", "市中心", "Marienplatz"),
        ("澳大利亚", "新南威尔士", "悉尼", "CBD", "George Street"),
    ]
    types = ["公寓", "别墅", "联排", "商住", "写字楼"]
    rows = []
    for i in range(200):
        country, province, city, district, street = cities[i % len(cities)]
        area = round(random.uniform(40, 280), 1)
        rooms = random.randint(1, 5)
        floor = random.randint(1, 35)
        year = random.randint(1995, 2024)
        base = {"中国": 45000, "美国": 52000, "英国": 48000, "日本": 55000, "法国": 46000, "德国": 40000, "澳大利亚": 42000}.get(
            country, 30000
        )
        pps = base * random.uniform(0.7, 1.4)
        price = round(area * pps, 0)
        cong = random.randint(0, 100)
        lat = 20 + random.uniform(-40, 40)
        lng = random.uniform(-160, 160)
        rows.append(
            (
                country,
                province,
                city,
                district,
                street,
                area,
                rooms,
                floor,
                year,
                price,
                round(pps, 1),
                cong,
                lat,
                lng,
                types[i % len(types)],
            )
        )
    c.executemany(
        """INSERT INTO housing_data
        (country, province, city, district, street, area, rooms, floor, build_year,
         price, price_per_sqm, congestion, latitude, longitude, property_type)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        rows,
    )


def seed_map_regions(c):
    regions = _default_map_regions()
    for r in regions:
        c.execute(
            """INSERT INTO map_regions
            (region_code, region_name, parent_code, level, lat, lng, avg_price, congestion, house_count, extra_json)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            r,
        )


def _default_map_regions():
    """region + extra_json(adcode/geo aliases) 便于前端加载二级/三级完整地图"""
    import json as _json

    def pack(code, name, parent, level, lat, lng, price, cong, cnt, adcode=None, aliases=None):
        extra = {}
        if adcode:
            extra["adcode"] = adcode
        if aliases:
            extra["aliases"] = aliases
        return (code, name, parent, level, lat, lng, price, cong, cnt, _json.dumps(extra, ensure_ascii=False) if extra else None)

    regions = [
        # 世界国家
        pack("CN", "中国", None, "country", 35.86, 104.19, 42000, 55, 80, "100000", ["China", "中华人民共和国"]),
        pack("US", "美国", None, "country", 37.09, -95.71, 48000, 62, 65, None, ["United States"]),
        pack("GB", "英国", None, "country", 55.37, -3.43, 45000, 48, 40, None, ["United Kingdom"]),
        pack("JP", "日本", None, "country", 36.20, 138.25, 52000, 70, 50, None, ["Japan"]),
        pack("FR", "法国", None, "country", 46.22, 2.21, 43000, 45, 35, None, ["France"]),
        pack("DE", "德国", None, "country", 51.16, 10.45, 38000, 40, 30, None, ["Germany"]),
        pack("AU", "澳大利亚", None, "country", -25.27, 133.77, 40000, 35, 28, None, ["Australia"]),
        pack("CA", "加拿大", None, "country", 56.13, -106.34, 41000, 38, 25, None, ["Canada"]),
        pack("KR", "韩国", None, "country", 35.90, 127.76, 47000, 58, 22, None, ["South Korea"]),
        pack("SG", "新加坡", None, "country", 1.35, 103.81, 60000, 75, 18, None, ["Singapore"]),
        # 美国州（示例二级）
        pack("US-CA", "加利福尼亚", "US", "province", 36.77, -119.41, 52000, 60, 20, None, ["California", "加州"]),
        pack("US-NY", "纽约州", "US", "province", 43.0, -75.0, 55000, 65, 18, None, ["New York"]),
        pack("US-TX", "德克萨斯", "US", "province", 31.0, -100.0, 28000, 45, 12, None, ["Texas"]),
        pack("US-CA-LA", "洛杉矶", "US-CA", "city", 34.05, -118.24, 58000, 70, 10, None, ["Los Angeles"]),
        pack("US-NY-NYC", "纽约市", "US-NY", "city", 40.71, -74.00, 72000, 75, 12, None, ["New York City"]),
        # 中国省级（二级）——覆盖主要省份，名称对齐 DataV 地图
        pack("CN-BJ", "北京", "CN", "province", 39.90, 116.40, 68000, 72, 25, "110000", ["北京市"]),
        pack("CN-SH", "上海", "CN", "province", 31.23, 121.47, 72000, 78, 28, "310000", ["上海市"]),
        pack("CN-TJ", "天津", "CN", "province", 39.12, 117.20, 42000, 55, 12, "120000", ["天津市"]),
        pack("CN-CQ", "重庆", "CN", "province", 29.56, 106.55, 28000, 50, 14, "500000", ["重庆市"]),
        pack("CN-GD", "广东", "CN", "province", 23.13, 113.26, 45000, 65, 30, "440000", ["广东省"]),
        pack("CN-ZJ", "浙江", "CN", "province", 30.27, 120.15, 42000, 55, 20, "330000", ["浙江省"]),
        pack("CN-JS", "江苏", "CN", "province", 32.06, 118.79, 38000, 52, 22, "320000", ["江苏省"]),
        pack("CN-SC", "四川", "CN", "province", 30.57, 104.06, 28000, 48, 18, "510000", ["四川省"]),
        pack("CN-SD", "山东", "CN", "province", 36.65, 117.00, 26000, 45, 16, "370000", ["山东省"]),
        pack("CN-HN", "河南", "CN", "province", 34.76, 113.65, 18000, 42, 15, "410000", ["河南省"]),
        pack("CN-HB", "湖北", "CN", "province", 30.59, 114.30, 22000, 46, 13, "420000", ["湖北省"]),
        pack("CN-HU", "湖南", "CN", "province", 28.23, 112.94, 20000, 44, 12, "430000", ["湖南省"]),
        pack("CN-FJ", "福建", "CN", "province", 26.08, 119.30, 32000, 48, 11, "350000", ["福建省"]),
        pack("CN-AH", "安徽", "CN", "province", 31.86, 117.28, 19000, 40, 10, "340000", ["安徽省"]),
        pack("CN-JX", "江西", "CN", "province", 28.68, 115.86, 17000, 38, 9, "360000", ["江西省"]),
        pack("CN-HE", "河北", "CN", "province", 38.04, 114.51, 16000, 42, 11, "130000", ["河北省"]),
        pack("CN-SX", "山西", "CN", "province", 37.87, 112.55, 14000, 36, 8, "140000", ["山西省"]),
        pack("CN-LN", "辽宁", "CN", "province", 41.80, 123.43, 18000, 40, 10, "210000", ["辽宁省"]),
        pack("CN-JL", "吉林", "CN", "province", 43.88, 125.32, 15000, 35, 7, "220000", ["吉林省"]),
        pack("CN-HL", "黑龙江", "CN", "province", 45.75, 126.65, 14000, 34, 8, "230000", ["黑龙江省"]),
        pack("CN-SN", "陕西", "CN", "province", 34.26, 108.95, 21000, 43, 11, "610000", ["陕西省"]),
        pack("CN-YN", "云南", "CN", "province", 25.04, 102.71, 18000, 40, 9, "530000", ["云南省"]),
        pack("CN-GZ", "贵州", "CN", "province", 26.65, 106.63, 15000, 38, 8, "520000", ["贵州省"]),
        pack("CN-GX", "广西", "CN", "province", 22.82, 108.32, 17000, 41, 9, "450000", ["广西壮族自治区", "广西"]),
        pack("CN-NX", "宁夏", "CN", "province", 38.47, 106.27, 12000, 30, 5, "640000", ["宁夏回族自治区", "宁夏"]),
        pack("CN-QH", "青海", "CN", "province", 36.62, 101.78, 11000, 28, 4, "630000", ["青海省"]),
        pack("CN-GS", "甘肃", "CN", "province", 36.06, 103.83, 12000, 32, 6, "620000", ["甘肃省"]),
        pack("CN-XJ", "新疆", "CN", "province", 43.79, 87.62, 13000, 33, 7, "650000", ["新疆维吾尔自治区", "新疆"]),
        pack("CN-XZ", "西藏", "CN", "province", 29.65, 91.13, 16000, 25, 3, "540000", ["西藏自治区", "西藏"]),
        pack("CN-NM", "内蒙古", "CN", "province", 40.82, 111.75, 14000, 30, 6, "150000", ["内蒙古自治区", "内蒙古"]),
        pack("CN-HI", "海南", "CN", "province", 20.03, 110.35, 25000, 35, 6, "460000", ["海南省"]),
        # 市级（三级）
        pack("CN-GD-GZ", "广州市", "CN-GD", "city", 23.13, 113.26, 42000, 60, 15, "440100", ["广州市"]),
        pack("CN-GD-SZ", "深圳市", "CN-GD", "city", 22.54, 114.05, 68000, 75, 16, "440300", ["深圳市"]),
        pack("CN-GD-DG", "东莞市", "CN-GD", "city", 23.02, 113.75, 28000, 55, 10, "441900", ["东莞市"]),
        pack("CN-GD-FS", "佛山市", "CN-GD", "city", 23.02, 113.12, 26000, 50, 9, "440600", ["佛山市"]),
        pack("CN-ZJ-HZ", "杭州市", "CN-ZJ", "city", 30.27, 120.15, 45000, 52, 12, "330100", ["杭州市"]),
        pack("CN-ZJ-NB", "宁波市", "CN-ZJ", "city", 29.87, 121.55, 32000, 48, 9, "330200", ["宁波市"]),
        pack("CN-JS-NJ", "南京市", "CN-JS", "city", 32.06, 118.79, 38000, 50, 11, "320100", ["南京市"]),
        pack("CN-JS-SZ", "苏州市", "CN-JS", "city", 31.30, 120.62, 40000, 55, 12, "320500", ["苏州市"]),
        pack("CN-SC-CD", "成都市", "CN-SC", "city", 30.57, 104.06, 30000, 48, 14, "510100", ["成都市"]),
        # 区县（四级；直辖市下区在三级地图中展示）
        pack("CN-GD-GZ-TH", "天河区", "CN-GD-GZ", "district", 23.135, 113.335, 48000, 68, 8, "440106", ["天河区"]),
        pack("CN-GD-GZ-YH", "越秀区", "CN-GD-GZ", "district", 23.129, 113.267, 52000, 62, 7, "440104", ["越秀区"]),
        pack("CN-GD-SZ-NS", "南山区", "CN-GD-SZ", "district", 22.531, 113.930, 75000, 45, 9, "440305", ["南山区"]),
        pack("CN-GD-SZ-FT", "福田区", "CN-GD-SZ", "district", 22.541, 114.055, 72000, 70, 8, "440304", ["福田区"]),
        pack("CN-ZJ-HZ-XH", "西湖区", "CN-ZJ-HZ", "district", 30.260, 120.130, 46000, 48, 7, "330106", ["西湖区"]),
        pack("CN-SC-CD-WH", "武侯区", "CN-SC-CD", "district", 30.640, 104.050, 31000, 55, 6, "510107", ["武侯区"]),
        pack("CN-BJ-CY", "朝阳区", "CN-BJ", "district", 39.92, 116.44, 72000, 80, 12, "110105", ["朝阳区"]),
        pack("CN-BJ-HD", "海淀区", "CN-BJ", "district", 39.96, 116.30, 75000, 68, 10, "110108", ["海淀区"]),
        pack("CN-BJ-XC", "西城区", "CN-BJ", "district", 39.91, 116.37, 90000, 70, 8, "110102", ["西城区"]),
        pack("CN-BJ-DC", "东城区", "CN-BJ", "district", 39.93, 116.42, 88000, 65, 7, "110101", ["东城区"]),
        pack("CN-SH-PD", "浦东新区", "CN-SH", "district", 31.22, 121.54, 78000, 82, 14, "310115", ["浦东新区"]),
        pack("CN-SH-XH", "徐汇区", "CN-SH", "district", 31.18, 121.43, 76000, 70, 9, "310104", ["徐汇区"]),
        pack("CN-SH-HP", "黄浦区", "CN-SH", "district", 31.23, 121.48, 95000, 75, 8, "310101", ["黄浦区"]),
        # 街道（挂在区下）
        pack("ST-BJ-JG", "建国路", "CN-BJ-CY", "street", 39.908, 116.458, 85000, 85, 5),
        pack("ST-BJ-ZGC", "中关村大街", "CN-BJ-HD", "street", 39.983, 116.316, 88000, 45, 4),
        pack("ST-BJ-XA", "西单北大街", "CN-BJ-XC", "street", 39.912, 116.374, 92000, 60, 3),
        pack("ST-SH-LJZ", "陆家嘴环路", "CN-SH-PD", "street", 31.235, 121.505, 92000, 90, 6),
        pack("ST-SH-HH", "淮海中路", "CN-SH-XH", "street", 31.220, 121.455, 90000, 55, 5),
        pack("ST-GZ-TH", "天河路", "CN-GD-GZ-TH", "street", 23.135, 113.325, 48000, 70, 7),
        pack("ST-SZ-KJY", "科技园路", "CN-GD-SZ-NS", "street", 22.540, 113.945, 72000, 40, 8),
        pack("ST-HZ-WS", "文三路", "CN-ZJ-HZ-XH", "street", 30.280, 120.130, 45000, 50, 6),
        pack("ST-CD-RM", "人民南路", "CN-SC-CD-WH", "street", 30.640, 104.070, 32000, 60, 5),
        pack("ST-NJ-ZSM", "中山路", "CN-JS-NJ", "street", 32.050, 118.790, 36000, 58, 4),
    ]
    return regions


def ensure_map_regions_upgraded():
    """已有库补充缺失区域与 extra_json"""
    with db_session() as conn:
        c = conn.cursor()
        for r in _default_map_regions():
            exist = c.execute("SELECT id, extra_json, parent_code FROM map_regions WHERE region_code=?", (r[0],)).fetchone()
            if not exist:
                c.execute(
                    """INSERT INTO map_regions
                    (region_code, region_name, parent_code, level, lat, lng, avg_price, congestion, house_count, extra_json)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    r,
                )
            else:
                if (not exist["extra_json"]) and r[9]:
                    c.execute("UPDATE map_regions SET extra_json=? WHERE region_code=?", (r[9], r[0]))
                # 同步父级与层级
                c.execute(
                    "UPDATE map_regions SET parent_code=?, region_name=?, level=? WHERE region_code=?",
                    (r[2], r[1], r[3], r[0]),
                )


# ---- Users ----
def get_user_by_id(uid):
    with db_session() as conn:
        return conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def get_user_by_username(username):
    with db_session() as conn:
        return conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()


def get_user_by_phone(phone):
    with db_session() as conn:
        return conn.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()


def list_users():
    with db_session() as conn:
        return conn.execute("SELECT id, username, phone, email, role, is_active, created_at FROM users ORDER BY id").fetchall()


def create_user(username, password, phone=None, email=None, role="viewer", permissions=None):
    phone = (phone or "").strip() or None
    email = (email or "").strip() or None
    username = (username or "").strip()
    role = role or "viewer"
    if not username or not password:
        raise ValueError("用户名和密码不能为空")
    with db_session() as conn:
        exist = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if exist:
            raise ValueError("用户名已存在")
        if phone:
            p = conn.execute("SELECT id FROM users WHERE phone=?", (phone,)).fetchone()
            if p:
                raise ValueError("手机号已被占用")
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, phone, email, role, is_active) VALUES (?,?,?,?,?,1)",
            (username, generate_password_hash(password), phone, email, role),
        )
        uid = cur.lastrowid
    if permissions is not None:
        set_user_permissions(uid, permissions)
    else:
        apply_role_default_permissions(uid, role)
    return uid


def update_user(uid, **kwargs):
    allowed = {"username", "phone", "email", "role", "is_active"}
    fields, vals = [], []
    for k, v in kwargs.items():
        if k not in allowed:
            continue
        if k in ("phone", "email") and v is not None:
            v = str(v).strip() or None
        # is_active 允许 0
        if k == "is_active":
            fields.append("is_active=?")
            vals.append(int(v))
            continue
        if v is not None or k in ("phone", "email"):
            fields.append(f"{k}=?")
            vals.append(v)
    if "password" in kwargs and kwargs["password"]:
        fields.append("password_hash=?")
        vals.append(generate_password_hash(kwargs["password"]))
    if not fields:
        return
    vals.append(uid)
    with db_session() as conn:
        if "phone" in kwargs:
            phone = (kwargs.get("phone") or "").strip() or None
            if phone:
                clash = conn.execute(
                    "SELECT id FROM users WHERE phone=? AND id<>?", (phone, uid)
                ).fetchone()
                if clash:
                    raise ValueError("手机号已被占用")
        conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id=?", vals)


def delete_user(uid):
    with db_session() as conn:
        conn.execute("DELETE FROM users WHERE id=?", (uid,))


def verify_password(user_row, password):
    return check_password_hash(user_row["password_hash"], password)


# ---- Housing ----
def list_housing(limit=500, offset=0, filters=None):
    sql = "SELECT * FROM housing_data WHERE 1=1"
    params = []
    if filters:
        for k in ("country", "province", "city", "street", "property_type"):
            if filters.get(k):
                sql += f" AND {k}=?"
                params.append(filters[k])
    sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    with db_session() as conn:
        return conn.execute(sql, params).fetchall()


def count_housing(filters=None):
    sql = "SELECT COUNT(*) AS n FROM housing_data WHERE 1=1"
    params = []
    if filters:
        for k in ("country", "province", "city"):
            if filters.get(k):
                sql += f" AND {k}=?"
                params.append(filters[k])
    with db_session() as conn:
        return conn.execute(sql, params).fetchone()["n"]


def get_housing(hid):
    with db_session() as conn:
        return conn.execute("SELECT * FROM housing_data WHERE id=?", (hid,)).fetchone()


def insert_housing(data):
    keys = [
        "country", "province", "city", "district", "street", "area", "rooms", "floor",
        "build_year", "price", "price_per_sqm", "congestion", "latitude", "longitude", "property_type",
    ]
    vals = [data.get(k) for k in keys]
    with db_session() as conn:
        cur = conn.execute(
            f"INSERT INTO housing_data ({','.join(keys)}) VALUES ({','.join('?'*len(keys))})",
            vals,
        )
        return cur.lastrowid


def update_housing(hid, data):
    keys = [
        "country", "province", "city", "district", "street", "area", "rooms", "floor",
        "build_year", "price", "price_per_sqm", "congestion", "latitude", "longitude", "property_type",
    ]
    fields = [f"{k}=?" for k in keys]
    vals = [data.get(k) for k in keys] + [hid]
    with db_session() as conn:
        conn.execute(f"UPDATE housing_data SET {', '.join(fields)} WHERE id=?", vals)


def delete_housing(hid):
    with db_session() as conn:
        conn.execute("DELETE FROM housing_data WHERE id=?", (hid,))


def housing_stats():
    with db_session() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM housing_data").fetchone()["n"]
        avg_price = conn.execute("SELECT AVG(price) AS a FROM housing_data").fetchone()["a"] or 0
        avg_pps = conn.execute("SELECT AVG(price_per_sqm) AS a FROM housing_data").fetchone()["a"] or 0
        by_city = conn.execute(
            """SELECT city, COUNT(*) AS cnt, AVG(price) AS avg_price, AVG(price_per_sqm) AS avg_pps,
                      AVG(congestion) AS avg_cong
               FROM housing_data GROUP BY city ORDER BY avg_price DESC LIMIT 20"""
        ).fetchall()
        by_type = conn.execute(
            "SELECT property_type, COUNT(*) AS cnt, AVG(price) AS avg_price FROM housing_data GROUP BY property_type"
        ).fetchall()
        by_year = conn.execute(
            """SELECT build_year AS y, AVG(price_per_sqm) AS avg_pps, COUNT(*) AS cnt
               FROM housing_data GROUP BY build_year ORDER BY y"""
        ).fetchall()
        congestion = conn.execute(
            """SELECT street, city, AVG(congestion) AS cong, AVG(price_per_sqm) AS pps, COUNT(*) AS cnt
               FROM housing_data GROUP BY street, city ORDER BY cong DESC LIMIT 30"""
        ).fetchall()
        monthly = conn.execute(
            """SELECT substr(created_at,1,7) AS m, COUNT(*) AS cnt, AVG(price) AS avg_price
               FROM housing_data GROUP BY m ORDER BY m"""
        ).fetchall()
        rooms_dist = conn.execute(
            "SELECT rooms, COUNT(*) AS cnt, AVG(price) AS avg_price FROM housing_data GROUP BY rooms ORDER BY rooms"
        ).fetchall()
        return {
            "total": total,
            "avg_price": round(avg_price, 0),
            "avg_pps": round(avg_pps, 1),
            "by_city": [dict(r) for r in by_city],
            "by_type": [dict(r) for r in by_type],
            "by_year": [dict(r) for r in by_year],
            "congestion": [dict(r) for r in congestion],
            "monthly": [dict(r) for r in monthly],
            "rooms_dist": [dict(r) for r in rooms_dist],
        }


def scatter_sample(limit=800):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT area, price, rooms, floor, price_per_sqm, congestion, city FROM housing_data LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


# ---- Map ----
def get_region(code):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM map_regions WHERE region_code=?", (code,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["extra"] = _parse_extra(d.get("extra_json"))
        return d


def _parse_extra(raw):
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {}


def get_regions(parent_code=None, level=None):
    with db_session() as conn:
        if parent_code is None and level == "country":
            rows = conn.execute("SELECT * FROM map_regions WHERE level='country'").fetchall()
        elif parent_code:
            rows = conn.execute(
                "SELECT * FROM map_regions WHERE parent_code=?", (parent_code,)
            ).fetchall()
        elif level:
            rows = conn.execute("SELECT * FROM map_regions WHERE level=?", (level,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM map_regions").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["extra"] = _parse_extra(d.get("extra_json"))
            out.append(d)
        return out


def get_streets_congestion(parent_code=None):
    with db_session() as conn:
        if parent_code:
            rows = conn.execute(
                """SELECT * FROM map_regions WHERE level='street' AND parent_code=?
                   ORDER BY congestion DESC""",
                (parent_code,),
            ).fetchall()
            if not rows:
                rows = conn.execute(
                    """SELECT * FROM map_regions WHERE level='street' AND parent_code LIKE ?
                       ORDER BY congestion DESC""",
                    (parent_code + "%",),
                ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM map_regions WHERE level='street' ORDER BY congestion DESC"
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["extra"] = _parse_extra(d.get("extra_json"))
            out.append(d)
        return out


def _hash_seed(text):
    h = 0
    for ch in text or "":
        h = (h * 131 + ord(ch)) & 0xFFFFFFFF
    return h


def _gen_metrics(parent, name, adcode, idx):
    """按地区名称稳定生成房价/拥堵/房源量"""
    seed = _hash_seed(f"{parent}|{name}|{adcode}|{idx}")
    base = 18000 + (seed % 70000)
    if parent and parent.startswith("CN-BJ"):
        base = 55000 + (seed % 45000)
    elif parent and parent.startswith("CN-SH"):
        base = 58000 + (seed % 42000)
    elif parent and parent.startswith("CN-GD"):
        base = 28000 + (seed % 45000)
    cong = 15 + (seed % 80)
    cnt = 3 + (seed % 28)
    return round(base, 0), int(cong), int(cnt)


def _infer_child_level(parent_level, parent_adcode=None):
    if parent_level == "country":
        return "province"
    if parent_level == "province":
        # 直辖市 adcode: 110000/120000/310000/500000 → 下级为区(district)，对外仍作为三级展示
        if parent_adcode and str(parent_adcode) in ("110000", "120000", "310000", "500000"):
            return "district"
        return "city"
    if parent_level == "city":
        return "district"
    if parent_level == "district":
        return "street"
    return "city"


def _code_from_adcode(parent_code, adcode, name, level):
    if adcode:
        return f"{parent_code}-{adcode}"
    safe = "".join(ch for ch in name if ch.isalnum())[:12] or "X"
    return f"{parent_code}-{level[:1].upper()}{safe}"


def sync_children_from_features(parent_code, features, child_level=None):
    """
    根据 GeoJSON 要素为父区域生成/更新子区域，并写入示例房源数据。
    features: [{name, adcode, lng, lat}]
    """
    parent = get_region(parent_code)
    if not parent:
        return {"ok": False, "msg": "父区域不存在", "children": []}

    parent_adcode = (parent.get("extra") or {}).get("adcode")
    level = child_level or _infer_child_level(parent["level"], parent_adcode)
    created = 0
    updated = 0

    with db_session() as conn:
        c = conn.cursor()
        for i, feat in enumerate(features or []):
            name = (feat.get("name") or "").strip()
            if not name:
                continue
            adcode = str(feat.get("adcode") or feat.get("id") or "").strip() or None
            lng = feat.get("lng")
            lat = feat.get("lat")
            if lng is None:
                lng = parent.get("lng") or 105
            if lat is None:
                lat = parent.get("lat") or 35

            # 优先按 adcode / 名称命中已有记录
            row = None
            if adcode:
                row = c.execute(
                    "SELECT * FROM map_regions WHERE parent_code=? AND extra_json LIKE ?",
                    (parent_code, f'%"{adcode}"%'),
                ).fetchone()
            if not row:
                row = c.execute(
                    "SELECT * FROM map_regions WHERE parent_code=? AND region_name=?",
                    (parent_code, name),
                ).fetchone()
            # 别名模糊：去掉省市区后缀
            if not row:
                short = name.replace("省", "").replace("市", "").replace("区", "").replace("县", "")
                row = c.execute(
                    "SELECT * FROM map_regions WHERE parent_code=? AND (region_name=? OR region_name LIKE ?)",
                    (parent_code, short, f"%{short}%"),
                ).fetchone()

            price, cong, cnt = _gen_metrics(parent_code, name, adcode, i)
            # 相对父级微调
            if parent.get("avg_price"):
                price = round(float(parent["avg_price"]) * (0.75 + (i % 7) * 0.08), 0)
            extra = {"aliases": [name]}
            if adcode:
                extra["adcode"] = str(adcode)

            if row:
                code = row["region_code"]
                # 保留手工街道；行政区域更新为推断层级
                new_level = row["level"] if row["level"] == "street" else level
                c.execute(
                    """UPDATE map_regions SET region_name=?, level=?, lat=?, lng=?,
                       avg_price=?, congestion=?, house_count=?, extra_json=?
                       WHERE id=?""",
                    (
                        name,
                        new_level,
                        lat,
                        lng,
                        price,
                        cong,
                        max(cnt, row["house_count"] or 0),
                        json.dumps(extra, ensure_ascii=False),
                        row["id"],
                    ),
                )
                updated += 1
            else:
                code = _code_from_adcode(parent_code, adcode, name, level)
                # 冲突则加后缀
                exist_code = c.execute(
                    "SELECT id FROM map_regions WHERE region_code=?", (code,)
                ).fetchone()
                if exist_code:
                    code = f"{code}-{i}"
                c.execute(
                    """INSERT INTO map_regions
                    (region_code, region_name, parent_code, level, lat, lng, avg_price, congestion, house_count, extra_json)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (
                        code,
                        name,
                        parent_code,
                        level,
                        lat,
                        lng,
                        price,
                        cong,
                        cnt,
                        json.dumps(extra, ensure_ascii=False),
                    ),
                )
                created += 1
                # 生成房源样本
                _insert_sample_housing(c, parent, name, level, price, cong, cnt, lat, lng)

            # 四级区县：自动生成街道
            if level == "district":
                _ensure_streets_for_district(c, code, name, lat, lng, price)

    children = get_regions(parent_code=parent_code)
    # 过滤掉错误挂到该父级的街道（街道应挂在 district 下）；展示行政子级
    admin_children = [r for r in children if r["level"] != "street"]
    if not admin_children and level == "street":
        admin_children = children
    stats = region_stats(parent_code)
    return {
        "ok": True,
        "created": created,
        "updated": updated,
        "child_level": level,
        "children": admin_children if admin_children else children,
        "stats": stats,
        "region": get_region(parent_code),
    }


def _insert_sample_housing(c, parent, place_name, level, pps, cong, cnt, lat, lng):
    import random

    country = "中国"
    province = parent.get("region_name") if parent.get("level") == "province" else ""
    city = place_name
    district = place_name if level == "district" else ""
    if parent.get("level") == "country":
        province = place_name
        city = place_name
    elif parent.get("level") == "province":
        province = parent.get("region_name")
        city = place_name
    elif parent.get("level") == "city":
        province = ""
        city = parent.get("region_name")
        district = place_name

    n = min(8, max(2, cnt // 3))
    types = ["公寓", "别墅", "联排", "商住", "写字楼"]
    for i in range(n):
        area = round(40 + (i * 17) % 180 + random.random() * 20, 1)
        rooms = 1 + i % 5
        price = round(area * float(pps) * (0.9 + (i % 5) * 0.04), 0)
        c.execute(
            """INSERT INTO housing_data
            (country, province, city, district, street, area, rooms, floor, build_year,
             price, price_per_sqm, congestion, latitude, longitude, property_type)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                country,
                province or place_name,
                city or place_name,
                district,
                f"{place_name}样板街道{i+1}",
                area,
                rooms,
                1 + i * 3,
                2000 + (i * 3) % 24,
                price,
                pps,
                cong,
                float(lat or 30) + i * 0.01,
                float(lng or 110) + i * 0.01,
                types[i % len(types)],
            ),
        )


def _ensure_streets_for_district(c, district_code, district_name, lat, lng, pps):
    exist = c.execute(
        "SELECT COUNT(*) AS n FROM map_regions WHERE parent_code=? AND level='street'",
        (district_code,),
    ).fetchone()["n"]
    if exist >= 3:
        return
    suffixes = ["中路", "大街", "步行街", "环路", "大道"]
    for i, suf in enumerate(suffixes[: 3 + exist]):
        code = f"ST-{district_code}-{i}"
        if c.execute("SELECT id FROM map_regions WHERE region_code=?", (code,)).fetchone():
            continue
        price, cong, cnt = _gen_metrics(district_code, district_name + suf, None, i)
        price = round(float(pps) * (1.05 + i * 0.03), 0)
        c.execute(
            """INSERT INTO map_regions
            (region_code, region_name, parent_code, level, lat, lng, avg_price, congestion, house_count, extra_json)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                code,
                f"{district_name}{suf}",
                district_code,
                "street",
                float(lat or 30) + 0.01 * (i - 1),
                float(lng or 110) + 0.01 * (i - 1),
                price,
                cong,
                cnt,
                None,
            ),
        )


def region_stats(region_code=None):
    """按区域汇总看板数据；无 code 时返回全局。图表字段始终有可用数据。"""
    region = get_region(region_code) if region_code else None
    children = get_regions(parent_code=region_code) if region_code else get_regions(level="country")
    admin = [r for r in children if r["level"] != "street"]
    streets = [r for r in children if r["level"] == "street"]
    if not streets and region_code:
        streets = get_streets_congestion(region_code)

    seed = _hash_seed(region_code or "world")
    total = 0
    avg_price = 0.0
    avg_pps = float(region["avg_price"]) if region and region.get("avg_price") else 0.0
    by_type = []
    by_year = []

    with db_session() as conn:
        if region:
            name = region["region_name"]
            short = (
                name.replace("省", "")
                .replace("市", "")
                .replace("区", "")
                .replace("县", "")
                .replace("自治", "")
            )
            like = f"%{short}%"
            row = conn.execute(
                """SELECT COUNT(*) AS n, AVG(price) AS ap, AVG(price_per_sqm) AS pps FROM housing_data
                   WHERE city LIKE ? OR province LIKE ? OR district LIKE ? OR street LIKE ?""",
                (like, like, like, like),
            ).fetchone()
            if row and row["n"]:
                total = int(row["n"])
                avg_price = float(row["ap"] or 0)
                avg_pps = float(row["pps"] or avg_pps or 0)

            by_type = conn.execute(
                """SELECT property_type, COUNT(*) AS cnt, AVG(price) AS avg_price FROM housing_data
                   WHERE city LIKE ? OR province LIKE ? OR district LIKE ? OR street LIKE ?
                   GROUP BY property_type""",
                (like, like, like, like),
            ).fetchall()
            by_year = conn.execute(
                """SELECT build_year AS y, AVG(price_per_sqm) AS avg_pps, COUNT(*) AS cnt
                   FROM housing_data
                   WHERE city LIKE ? OR province LIKE ? OR district LIKE ? OR street LIKE ?
                   GROUP BY build_year ORDER BY y""",
                (like, like, like, like),
            ).fetchall()
        else:
            total = conn.execute("SELECT COUNT(*) AS n FROM housing_data").fetchone()["n"]
            avg_price = conn.execute("SELECT AVG(price) AS a FROM housing_data").fetchone()["a"] or 0
            avg_pps = conn.execute("SELECT AVG(price_per_sqm) AS a FROM housing_data").fetchone()["a"] or 0
            by_type = conn.execute(
                "SELECT property_type, COUNT(*) AS cnt, AVG(price) AS avg_price FROM housing_data GROUP BY property_type"
            ).fetchall()
            by_year = conn.execute(
                """SELECT build_year AS y, AVG(price_per_sqm) AS avg_pps, COUNT(*) AS cnt
                   FROM housing_data GROUP BY build_year ORDER BY y"""
            ).fetchall()

    # 子区域排行（地图子级）
    source = admin if admin else children
    if not source and region:
        source = [region]
    by_city = []
    for i, r in enumerate((source or [])[:20]):
        pps = float(r.get("avg_price") or avg_pps or 30000)
        cnt = int(r.get("house_count") or (3 + (seed + i) % 20))
        by_city.append(
            {
                "city": r["region_name"],
                "cnt": cnt,
                "avg_price": round(pps * (70 + (seed + i * 3) % 50), 0),
                "avg_pps": pps,
                "avg_cong": int(r.get("congestion") or (20 + (seed + i * 5) % 70)),
            }
        )

    cong_src = streets if streets else admin
    congestion = []
    for i, r in enumerate((cong_src or [])[:30]):
        congestion.append(
            {
                "street": r["region_name"],
                "city": region["region_name"] if region else "",
                "cong": int(r.get("congestion") or (15 + (seed + i * 9) % 80)),
                "pps": float(r.get("avg_price") or avg_pps or 30000),
                "cnt": int(r.get("house_count") or 1),
            }
        )

    by_type = [dict(r) for r in by_type] if by_type else []
    if not by_type:
        types = ["公寓", "别墅", "联排", "商住", "写字楼"]
        base_pps = avg_pps or (region and region.get("avg_price")) or 35000
        by_type = [
            {
                "property_type": t,
                "cnt": 6 + (seed + i * 11) % 45,
                "avg_price": round(float(base_pps) * (75 + i * 12), 0),
            }
            for i, t in enumerate(types)
        ]

    by_year = [dict(r) for r in by_year] if by_year else []
    if not by_year:
        base = float(avg_pps or (region and region.get("avg_price")) or 32000)
        by_year = [
            {
                "y": y,
                "avg_pps": round(base * (0.72 + (y - 2005) * 0.018 + ((seed + y) % 9) * 0.008), 1),
                "cnt": 2 + ((seed + y) % 8),
            }
            for y in range(2008, 2025)
        ]

    # KPI 兜底
    if not total:
        total = sum(x.get("cnt", 0) for x in by_city) or sum(x.get("cnt", 0) for x in by_type) or 10
    if not avg_pps:
        avg_pps = float(region["avg_price"]) if region and region.get("avg_price") else (
            sum(x["avg_pps"] for x in by_city) / len(by_city) if by_city else 30000
        )
    if not avg_price:
        avg_price = avg_pps * 95

    monthly = []
    for m in range(1, 13):
        monthly.append(
            {
                "m": f"2024-{m:02d}",
                "cnt": 5 + (seed + m * 3) % 30,
                "avg_price": round(avg_price * (0.9 + (m % 5) * 0.03), 0),
            }
        )

    return {
        "total": int(total or 0),
        "avg_price": round(float(avg_price or 0), 0),
        "avg_pps": round(float(avg_pps or 0), 1),
        "by_city": by_city,
        "by_type": by_type,
        "by_year": by_year,
        "congestion": congestion,
        "monthly": monthly,
        "rooms_dist": [
            {"rooms": r, "cnt": 4 + (seed + r * 5) % 20, "avg_price": round(avg_price * (0.7 + r * 0.12), 0)}
            for r in range(1, 6)
        ],
        "region": region,
        "region_name": region["region_name"] if region else "全球",
        "child_count": len(admin),
        "street_count": len(streets),
    }


# ---- Theme / Settings ----
def get_theme():
    with db_session() as conn:
        row = conn.execute("SELECT * FROM theme_settings WHERE id=1").fetchone()
        if not row:
            return Config.DEFAULT_THEME
        return {
            "bg_primary": row["bg_primary"],
            "bg_secondary": row["bg_secondary"],
            "accent": row["accent"],
            "accent2": row["accent2"],
            "text": row["text_color"],
            "text_muted": row["text_muted"],
            "card_bg": row["card_bg"],
            "border": row["border_color"],
            "font_family": row["font_family"],
            "chart_theme": row["chart_theme"],
            "map_theme": row["map_theme"],
        }


def save_theme(data):
    with db_session() as conn:
        conn.execute(
            """UPDATE theme_settings SET
            bg_primary=?, bg_secondary=?, accent=?, accent2=?, text_color=?, text_muted=?,
            card_bg=?, border_color=?, font_family=?, chart_theme=?, map_theme=?, updated_at=?
            WHERE id=1""",
            (
                data.get("bg_primary"),
                data.get("bg_secondary"),
                data.get("accent"),
                data.get("accent2"),
                data.get("text"),
                data.get("text_muted"),
                data.get("card_bg"),
                data.get("border"),
                data.get("font_family"),
                data.get("chart_theme"),
                data.get("map_theme"),
                datetime.now().isoformat(),
            ),
        )


def get_db_config():
    with db_session() as conn:
        row = conn.execute("SELECT * FROM db_config WHERE id=1").fetchone()
        return dict(row) if row else {}


def save_db_config(data):
    with db_session() as conn:
        conn.execute(
            """UPDATE db_config SET db_type=?, host=?, port=?, database_name=?,
            username=?, password=?, sqlite_path=? WHERE id=1""",
            (
                data.get("db_type", "sqlite"),
                data.get("host"),
                data.get("port"),
                data.get("database_name"),
                data.get("username"),
                data.get("password"),
                data.get("sqlite_path"),
            ),
        )


def log_prediction(user_id, params, predicted, image_path=None):
    with db_session() as conn:
        conn.execute(
            """INSERT INTO prediction_logs
            (user_id, area, rooms, floor, build_year, city, predicted_price, image_path)
            VALUES (?,?,?,?,?,?,?,?)""",
            (
                user_id,
                params.get("area"),
                params.get("rooms"),
                params.get("floor"),
                params.get("build_year"),
                params.get("city"),
                predicted,
                image_path,
            ),
        )


def row_to_dict(row):
    if row is None:
        return None
    return dict(row)


def export_housing_rows():
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM housing_data ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def bulk_insert_housing(rows):
    with db_session() as conn:
        for data in rows:
            keys = [
                "country", "province", "city", "district", "street", "area", "rooms", "floor",
                "build_year", "price", "price_per_sqm", "congestion", "latitude", "longitude", "property_type",
            ]
            vals = [data.get(k) for k in keys]
            conn.execute(
                f"INSERT INTO housing_data ({','.join(keys)}) VALUES ({','.join('?'*len(keys))})",
                vals,
            )