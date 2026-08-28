# -*- coding: utf-8 -*-
"""房屋数据分析可视化及房价预测系统"""
import csv
import io
import json
import os
from functools import wraps
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    send_file,
    flash,
)
from werkzeug.utils import secure_filename
from config import Config
import database as db
from captcha_util import generate_captcha
import predictor

app = Flask(__name__)
app.config.from_object(Config)


# ---------- Auth helpers ----------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") not in roles and session.get("role") != "admin":
                flash("权限不足", "error")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)

        return decorated

    return decorator


def permission_required(*codes):
    """任一权限满足即可；admin 超级管理员默认放行全部"""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") == "admin":
                return f(*args, **kwargs)
            uid = session.get("user_id")
            # 以数据库实时权限为准
            perms = db.get_user_permissions(uid)
            session["permissions"] = perms
            if any(code in perms for code in codes):
                return f(*args, **kwargs)
            # 超级管理员兜底（库中 role 已变更为 admin）
            user = db.get_user_by_id(uid)
            if user and user["role"] == "admin":
                session["role"] = "admin"
                session["permissions"] = db.get_user_permissions(uid)
                return f(*args, **kwargs)
            flash("权限不足，请联系超级管理员开通", "error")
            return redirect(url_for("dashboard"))

        return decorated

    return decorator


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return db.get_user_by_id(uid)


def inject_common():
    uid = session.get("user_id")
    role = session.get("role")
    perms = session.get("permissions")
    if uid:
        # 每次从库刷新，避免空权限导致菜单消失
        try:
            perms = db.get_user_permissions(uid)
            if not perms:
                # 按角色补齐默认权限
                db.apply_role_default_permissions(uid, role or "viewer")
                perms = db.get_user_permissions(uid)
            session["permissions"] = perms
            user = db.get_user_by_id(uid)
            if user and not role:
                role = user["role"]
                session["role"] = role
        except Exception:
            perms = perms or []
    return {
        "theme": db.get_theme(),
        "user": current_user(),
        "role": role,
        "permissions": perms or [],
    }


@app.context_processor
def ctx():
    return inject_common()


# ---------- Auth routes ----------
@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/captcha")
def captcha():
    code, buf = generate_captcha()
    session["captcha"] = code.lower()
    return send_file(buf, mimetype="image/png")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    login_type = request.form.get("login_type", "username")
    password = request.form.get("password", "")
    captcha_in = (request.form.get("captcha") or "").strip().lower()
    if captcha_in != session.get("captcha", ""):
        flash("验证码错误", "error")
        return render_template("login.html")

    user = None
    if login_type == "phone":
        phone = request.form.get("phone", "").strip()
        user = db.get_user_by_phone(phone)
    else:
        username = request.form.get("username", "").strip()
        user = db.get_user_by_username(username)

    if not user or not user["is_active"] or not db.verify_password(user, password):
        flash("账号或密码错误", "error")
        return render_template("login.html")

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["role"] = user["role"]
    # admin 超级管理员：强制同步全权限
    if user["role"] == "admin":
        db.apply_role_default_permissions(user["id"], "admin")
    session["permissions"] = db.get_user_permissions(user["id"])
    session.pop("captcha", None)
    return redirect(url_for("dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- Pages ----------
@app.route("/dashboard")
@login_required
def dashboard():
    stats = db.housing_stats()
    streets = db.get_streets_congestion()
    return render_template("dashboard.html", stats=stats, streets=streets, page="dashboard")


@app.route("/map")
@login_required
def map_page():
    """已与可视化大屏合并，保留路由兼容旧链接"""
    return redirect(url_for("dashboard"))


@app.route("/charts")
@login_required
def charts_page():
    return render_template("charts.html", page="charts")


@app.route("/charts/<int:page_id>")
@login_required
def charts_paged(page_id):
    return render_template("charts.html", page="charts", page_id=page_id)


@app.route("/prediction")
@login_required
def prediction_page():
    return render_template("prediction.html", page="prediction")


@app.route("/users")
@login_required
@permission_required("user_manage")
def users_page():
    users = db.list_users_with_permissions()
    perms = db.list_permissions()
    return render_template("users.html", page="users", users=users, all_permissions=perms)


@app.route("/user-manage")
@login_required
@permission_required("user_manage")
def user_manage_page():
    """豆包风格用户与权限管理中心"""
    users = db.list_users_with_permissions()
    perms = db.list_permissions()
    cats = []
    for p in perms:
        if p["category"] not in cats:
            cats.append(p["category"])
    return render_template(
        "user_manage.html",
        page="user_manage",
        users=users,
        all_permissions=perms,
        perm_categories=cats,
        role_defaults=db.ROLE_DEFAULT_PERMS,
    )


@app.route("/data")
@login_required
@permission_required("data_manage")
def data_page():
    rows = [dict(r) for r in db.list_housing(limit=100)]
    total = db.count_housing()
    return render_template("data.html", page="data", rows=rows, total=total)


@app.route("/settings")
@login_required
@permission_required("settings_manage")
def settings_page():
    return render_template("settings.html", page="settings", db_config=db.get_db_config())


@app.route("/theme")
@login_required
@permission_required("theme_manage")
def theme_page():
    return render_template("theme.html", page="theme")


# ---------- API: stats / charts ----------
@app.route("/api/stats")
@login_required
def api_stats():
    return jsonify(db.housing_stats())


@app.route("/api/scatter")
@login_required
def api_scatter():
    return jsonify(db.scatter_sample())


@app.route("/api/chart/<name>")
@login_required
def api_chart(name):
    stats = db.housing_stats()
    scatter = db.scatter_sample(500)

    if name == "stacked_area":
        years = [r["y"] for r in stats["by_year"]]
        return jsonify(
            {
                "years": years,
                "series": [
                    {"name": "均价/㎡", "data": [round(r["avg_pps"] or 0, 0) for r in stats["by_year"]]},
                    {"name": "成交量", "data": [r["cnt"] * 1000 for r in stats["by_year"]]},
                ],
            }
        )
    if name == "bump":
        cities = [r["city"] for r in stats["by_city"][:8]]
        return jsonify({"cities": cities, "ranks": list(range(1, len(cities) + 1)), "prices": [round(r["avg_price"] or 0) for r in stats["by_city"][:8]]})
    if name == "dynamic_line":
        return jsonify({"months": [r["m"] or "2024-01" for r in stats["monthly"]] or ["2024-01", "2024-02"], "values": [round(r["avg_price"] or 0) for r in stats["monthly"]] or [1e6, 1.1e6]})
    if name == "broken_axis":
        return jsonify({"cities": [r["city"] for r in stats["by_city"][:10]], "values": [round(r["avg_price"] or 0) for r in stats["by_city"][:10]]})
    if name == "stacked_bar":
        return jsonify(
            {
                "types": [r["property_type"] for r in stats["by_type"]],
                "counts": [r["cnt"] for r in stats["by_type"]],
                "prices": [round(r["avg_price"] or 0) for r in stats["by_type"]],
            }
        )
    if name == "waterfall":
        base = stats["avg_price"]
        return jsonify(
            {
                "labels": ["基准", "地段", "面积", "楼层", "年份", "拥堵", "最终"],
                "values": [base, base * 0.12, base * 0.08, base * 0.03, base * 0.05, -base * 0.04, base * 1.24],
            }
        )
    if name == "dynamic_bar":
        return jsonify({"names": [r["street"] for r in stats["congestion"][:12]], "values": [round(r["pps"] or 0) for r in stats["congestion"][:12]]})
    if name == "matrix_bar":
        return jsonify({"items": [{"name": r["city"], "value": round(r["avg_pps"] or 0), "cong": round(r["avg_cong"] or 0)} for r in stats["by_city"][:16]]})
    if name == "scroll_legend":
        return jsonify({"streets": [r["street"] for r in stats["congestion"]], "cong": [round(r["cong"] or 0) for r in stats["congestion"]], "pps": [round(r["pps"] or 0) for r in stats["congestion"]]})
    if name == "anscombe":
        # 安斯库姆四组近似
        import random

        def gen(n=40, slope=2, noise=5):
            xs = [i for i in range(n)]
            ys = [slope * x + random.uniform(-noise, noise) + 20 for x in xs]
            return list(zip(xs, ys))

        return jsonify({"sets": [gen(40, 2, 3), gen(40, 2, 8), gen(40, 0.5, 2), gen(40, 3, 12)]})
    if name == "theme_river":
        months = [r["m"] or f"M{i}" for i, r in enumerate(stats["monthly"])] or [f"2024-{i:02d}" for i in range(1, 7)]
        types = [r["property_type"] for r in stats["by_type"]] or ["公寓", "别墅"]
        data = []
        for i, m in enumerate(months):
            for j, t in enumerate(types):
                data.append([m, 20 + (i * 3 + j * 7) % 40, t])
        return jsonify({"data": data, "types": types})
    if name == "pictorial":
        return jsonify({"cities": [r["city"] for r in stats["by_city"][:8]], "values": [round((r["avg_price"] or 0) / 10000, 1) for r in stats["by_city"][:8]]})
    if name == "calendar":
        import random
        from datetime import date, timedelta

        start = date(2024, 1, 1)
        data = [[(start + timedelta(days=i)).isoformat(), random.randint(5, 100)] for i in range(366)]
        return jsonify({"data": data, "year": "2024"})
    if name == "heatmap":
        labels = ["面积", "房间", "楼层", "年份", "单价", "拥堵"]
        # 相关矩阵示意
        matrix = [
            [1, 0.6, 0.2, 0.1, 0.8, -0.2],
            [0.6, 1, 0.15, 0.05, 0.55, -0.1],
            [0.2, 0.15, 1, 0.3, 0.25, 0.05],
            [0.1, 0.05, 0.3, 1, 0.4, -0.05],
            [0.8, 0.55, 0.25, 0.4, 1, -0.3],
            [-0.2, -0.1, 0.05, -0.05, -0.3, 1],
        ]
        data = [[i, j, matrix[i][j]] for i in range(6) for j in range(6)]
        return jsonify({"labels": labels, "data": data})
    if name == "single_axis":
        return jsonify({"data": [[i, s["price_per_sqm"]] for i, s in enumerate(scatter[:100])]})
    if name == "nebula":
        return jsonify({"data": [[s["area"], s["price"] / 10000, s["rooms"]] for s in scatter]})
    if name == "corr_scatter":
        return jsonify({"data": [[s["area"], s["price_per_sqm"]] for s in scatter], "data2": [[s["congestion"], s["price_per_sqm"]] for s in scatter]})
    if name == "radial_tree":
        children = []
        for city in stats["by_city"][:6]:
            children.append(
                {
                    "name": city["city"],
                    "children": [
                        {"name": f"均价{round((city['avg_price'] or 0)/10000,1)}万", "value": city["avg_price"]},
                        {"name": f"样本{city['cnt']}", "value": city["cnt"]},
                    ],
                }
            )
        return jsonify({"name": "房源市场", "children": children})
    if name == "graph":
        nodes = [{"id": r["city"], "name": r["city"], "symbolSize": max(20, (r["cnt"] or 1) * 2), "value": r["avg_price"]} for r in stats["by_city"][:12]]
        links = []
        for i in range(len(nodes) - 1):
            links.append({"source": nodes[i]["id"], "target": nodes[i + 1]["id"]})
            if i + 2 < len(nodes):
                links.append({"source": nodes[i]["id"], "target": nodes[i + 2]["id"]})
        return jsonify({"nodes": nodes, "links": links})
    if name == "webkit":
        cats = list({r["property_type"] for r in stats["by_type"]})
        nodes = [{"name": "房价系统", "category": 0, "value": 100}]
        links = []
        for i, c in enumerate(cats):
            nodes.append({"name": c, "category": 1, "value": 50})
            links.append({"source": "房价系统", "target": c})
        for r in stats["by_city"][:8]:
            nodes.append({"name": r["city"], "category": 2, "value": r["cnt"]})
            links.append({"source": cats[0] if cats else "房价系统", "target": r["city"]})
        return jsonify({"nodes": nodes, "links": links, "categories": [{"name": "系统"}, {"name": "类型"}, {"name": "城市"}]})
    if name == "parallel_aqi":
        # 用拥堵等字段模拟平行坐标
        data = [[s["area"], s["rooms"], s["floor"], s["price_per_sqm"], s["congestion"]] for s in scatter[:80]]
        return jsonify({"data": data, "dims": ["面积", "房间", "楼层", "单价", "拥堵指数"]})
    if name == "gauge":
        avg_cong = sum(r["cong"] or 0 for r in stats["congestion"][:10]) / max(1, len(stats["congestion"][:10]))
        return jsonify({"value": round(avg_cong, 1), "price_index": min(100, round(stats["avg_pps"] / 800, 1))})
    if name == "dashed_bar":
        return jsonify({"labels": [r["rooms"] for r in stats["rooms_dist"]], "values": [round(r["avg_price"] or 0) for r in stats["rooms_dist"]]})
    if name == "nested_pie":
        return jsonify(
            {
                "outer": [{"name": r["city"], "value": r["cnt"]} for r in stats["by_city"][:8]],
                "inner": [{"name": r["property_type"], "value": r["cnt"]} for r in stats["by_type"]],
            }
        )
    if name == "bar3d":
        data = []
        cities = [r["city"] for r in stats["by_city"][:6]]
        for i, c in enumerate(cities):
            for j in range(5):
                data.append([i, j, round((stats["by_city"][i]["avg_price"] or 1e6) / 1e5 * (j + 1) / 3, 1)])
        return jsonify({"cities": cities, "hours": ["早", "午", "晚", "夜", "深夜"], "data": data})
    if name == "scatter3d":
        return jsonify({"data": [[s["area"], s["rooms"], s["price"] / 10000] for s in scatter[:200]]})
    if name == "npm_graph":
        # 简化依赖图
        nodes = [{"id": str(i), "name": f"N{i}", "symbolSize": 8 + (i % 10)} for i in range(80)]
        links = [{"source": str(i), "target": str((i * 7 + 3) % 80)} for i in range(120)]
        return jsonify({"nodes": nodes, "links": links})
    return jsonify({"error": "unknown chart"}), 404


# ---------- API: map ----------
@app.route("/api/map/regions")
@login_required
def api_map_regions():
    parent = request.args.get("parent")
    level = request.args.get("level", "country")
    if parent:
        regions = db.get_regions(parent_code=parent)
    else:
        regions = db.get_regions(level=level)
    return jsonify(regions)


@app.route("/api/map/region/<code>")
@login_required
def api_map_region(code):
    r = db.get_region(code)
    children = db.get_regions(parent_code=code)
    admin = [c for c in children if c.get("level") != "street"]
    stats = db.region_stats(code)
    return jsonify({"region": r, "children": admin or children, "all_children": children, "stats": stats})


@app.route("/api/map/streets")
@login_required
def api_map_streets():
    parent = request.args.get("parent")
    return jsonify(db.get_streets_congestion(parent))


@app.route("/api/map/sync", methods=["POST"])
@login_required
def api_map_sync():
    """根据地图要素生成子区域及对应房源数据"""
    data = request.get_json(force=True) or {}
    parent_code = data.get("parent_code")
    if not parent_code:
        return jsonify({"ok": False, "msg": "缺少 parent_code"}), 400
    result = db.sync_children_from_features(
        parent_code,
        data.get("features") or [],
        data.get("child_level"),
    )
    return jsonify(result)


@app.route("/api/map/stats/<code>")
@login_required
def api_map_stats(code):
    return jsonify(db.region_stats(None if code == "world" else code))


@app.route("/api/theme", methods=["GET", "POST"])
@login_required
def api_theme():
    if request.method == "GET":
        return jsonify(db.get_theme())
    if session.get("role") not in ("admin", "analyst"):
        return jsonify({"ok": False, "msg": "权限不足"}), 403
    data = request.get_json(force=True)
    db.save_theme(data)
    return jsonify({"ok": True, "theme": db.get_theme()})


# ---------- API: users ----------
@app.route("/api/users", methods=["GET", "POST"])
@login_required
@permission_required("user_manage")
def api_users():
    if request.method == "GET":
        return jsonify(db.list_users_with_permissions())
    data = request.get_json(force=True) or {}
    try:
        uid = db.create_user(
            data.get("username"),
            data.get("password") or "",
            data.get("phone"),
            data.get("email"),
            data.get("role", "viewer"),
            data.get("permissions"),
        )
        return jsonify({"ok": True, "id": uid})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 400


@app.route("/api/users/<int:uid>", methods=["PUT", "DELETE"])
@login_required
@permission_required("user_manage")
def api_user_item(uid):
    if request.method == "DELETE":
        if uid == session.get("user_id"):
            return jsonify({"ok": False, "msg": "不能删除当前登录用户"}), 400
        db.delete_user(uid)
        return jsonify({"ok": True})
    data = request.get_json(force=True) or {}
    try:
        perms = data.pop("permissions", None)
        apply_role = data.pop("apply_role_defaults", False)
        db.update_user(uid, **data)
        if apply_role and data.get("role"):
            db.apply_role_default_permissions(uid, data["role"])
        elif perms is not None:
            db.set_user_permissions(uid, perms)
        # 若改的是当前用户，刷新 session 权限
        if uid == session.get("user_id"):
            if data.get("role"):
                session["role"] = data["role"]
            session["permissions"] = db.get_user_permissions(uid)
        return jsonify({"ok": True, "permissions": db.get_user_permissions(uid)})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 400


@app.route("/api/permissions", methods=["GET"])
@login_required
@permission_required("user_manage")
def api_permissions():
    return jsonify({
        "permissions": db.list_permissions(),
        "role_defaults": db.ROLE_DEFAULT_PERMS,
    })


@app.route("/api/users/<int:uid>/permissions", methods=["GET", "PUT"])
@login_required
@permission_required("user_manage")
def api_user_permissions(uid):
    if request.method == "GET":
        return jsonify({
            "user_id": uid,
            "permissions": db.get_user_permissions(uid),
        })
    data = request.get_json(force=True) or {}
    codes = data.get("permissions") or []
    db.set_user_permissions(uid, codes)
    if uid == session.get("user_id"):
        session["permissions"] = db.get_user_permissions(uid)
    return jsonify({"ok": True, "permissions": db.get_user_permissions(uid)})


# ---------- API: housing CRUD / import export ----------
@app.route("/api/housing", methods=["GET", "POST"])
@login_required
@role_required("admin", "analyst")
def api_housing():
    if request.method == "GET":
        page = int(request.args.get("page", 1))
        limit = int(request.args.get("limit", 50))
        filters = {k: request.args.get(k) for k in ("country", "province", "city", "street", "property_type") if request.args.get(k)}
        rows = [dict(r) for r in db.list_housing(limit=limit, offset=(page - 1) * limit, filters=filters)]
        return jsonify({"rows": rows, "total": db.count_housing(filters)})
    data = request.get_json(force=True)
    hid = db.insert_housing(data)
    predictor.reset_model()
    return jsonify({"ok": True, "id": hid})


@app.route("/api/housing/<int:hid>", methods=["PUT", "DELETE"])
@login_required
@role_required("admin", "analyst")
def api_housing_item(hid):
    if request.method == "DELETE":
        db.delete_housing(hid)
        predictor.reset_model()
        return jsonify({"ok": True})
    data = request.get_json(force=True)
    db.update_housing(hid, data)
    predictor.reset_model()
    return jsonify({"ok": True})


@app.route("/api/housing/export")
@login_required
@role_required("admin", "analyst")
def api_housing_export():
    rows = db.export_housing_rows()
    if not rows:
        return jsonify({"ok": False, "msg": "无数据"}), 400
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)
    return send_file(mem, mimetype="text/csv", as_attachment=True, download_name="housing_export.csv")


@app.route("/api/housing/import", methods=["POST"])
@login_required
@role_required("admin", "analyst")
def api_housing_import():
    f = request.files.get("file")
    if not f:
        return jsonify({"ok": False, "msg": "未上传文件"}), 400
    content = f.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    rows = []
    for row in reader:
        item = {}
        for k in (
            "country", "province", "city", "district", "street", "area", "rooms", "floor",
            "build_year", "price", "price_per_sqm", "congestion", "latitude", "longitude", "property_type",
        ):
            v = row.get(k)
            if k in ("area", "price", "price_per_sqm", "latitude", "longitude") and v not in (None, ""):
                item[k] = float(v)
            elif k in ("rooms", "floor", "build_year", "congestion") and v not in (None, ""):
                item[k] = int(float(v))
            else:
                item[k] = v
        rows.append(item)
    db.bulk_insert_housing(rows)
    predictor.reset_model()
    return jsonify({"ok": True, "count": len(rows)})


@app.route("/api/dbconfig", methods=["GET", "POST"])
@login_required
@role_required("admin")
def api_dbconfig():
    if request.method == "GET":
        cfg = db.get_db_config()
        if "password" in cfg and cfg["password"]:
            cfg["password"] = "******"
        return jsonify(cfg)
    data = request.get_json(force=True)
    db.save_db_config(data)
    return jsonify({"ok": True})


# ---------- Prediction ----------
@app.route("/api/predict", methods=["POST"])
@login_required
def api_predict():
    data = request.get_json(force=True) if request.is_json else request.form.to_dict()
    area = float(data.get("area", 90))
    rooms = int(data.get("rooms", 3))
    floor = int(data.get("floor", 10))
    build_year = int(data.get("build_year", 2015))
    city = data.get("city", "北京市")
    congestion = float(data.get("congestion", 50))
    price = predictor.predict_price(area, rooms, floor, build_year, city, congestion)
    db.log_prediction(session.get("user_id"), data, price)
    return jsonify({"ok": True, "predicted_price": price, "unit_price": round(price / area, 1)})


@app.route("/api/predict/image", methods=["POST"])
@login_required
def api_predict_image():
    f = request.files.get("image")
    if not f:
        return jsonify({"ok": False, "msg": "请上传图片"}), 400
    filename = secure_filename(f.filename or "upload.png")
    path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    f.save(path)
    area = float(request.form.get("area", 90))
    rooms = int(request.form.get("rooms", 3))
    floor = int(request.form.get("floor", 10))
    build_year = int(request.form.get("build_year", 2015))
    city = request.form.get("city", "北京市")
    price, cong = predictor.predict_from_image(path, area, rooms, floor, build_year, city)
    params = {"area": area, "rooms": rooms, "floor": floor, "build_year": build_year, "city": city, "congestion": cong}
    db.log_prediction(session.get("user_id"), params, price, filename)
    return jsonify(
        {
            "ok": True,
            "predicted_price": price,
            "unit_price": round(price / area, 1),
            "inferred_congestion": cong,
            "image": url_for("static", filename=f"uploads/{filename}"),
        }
    )


def create_app():
    db.init_db()
    return app


if __name__ == "__main__":
    db.init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)