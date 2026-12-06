"""골프웨어 최저가 비교 — 웹 서버 (Flask).

    pip install -r requirements.txt
    python seed_demo.py        # (선택) API 키 없이 데모 데이터로 실행해보기
    python app.py              # http://localhost:8000
"""
import logging
import os
import re
import threading
import time
from datetime import date

from flask import Flask, g, jsonify, request, send_from_directory

from collector import service, store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("golf")

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.json.ensure_ascii = False

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
SALE_THRESHOLD = 10  # 90일 최고가 대비 10% 이상 싸면 '시즌오프 할인'


# ---------- DB 연결 (요청마다 하나) ----------
def db():
    if "db" not in g:
        g.db = store.connect()
    return g.db


@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


# ---------- 상품 요약 (가격 이력이 바뀔 때만 다시 계산) ----------
_cache = {"key": None, "items": []}
_cache_lock = threading.Lock()


def summaries(conn):
    key = (conn.execute("SELECT COALESCE(MAX(id), 0) FROM price_history").fetchone()[0],
           conn.execute("SELECT COUNT(*) FROM offers").fetchone()[0], date.today())
    with _cache_lock:
        if _cache["key"] == key:
            return _cache["items"]
    rows = conn.execute(
        "SELECT p.id, p.brand, p.style_code, p.name, p.category, p.gender, p.image_url,"
        " MIN(o.price) AS low, MAX(o.price) AS high, COUNT(o.id) AS malls"
        " FROM products p JOIN offers o ON o.product_id = p.id AND o.in_stock = 1"
        " GROUP BY p.id"
    ).fetchall()
    items = []
    for r in rows:
        hist = service.daily_lowest(conn, r["id"])
        high90 = max([r["low"]] + [h[1] for h in hist])
        items.append({
            "id": r["id"], "brand": r["brand"], "code": r["style_code"], "name": r["name"],
            "cat": r["category"], "gender": r["gender"], "image": r["image_url"],
            "low": r["low"], "gap": r["high"] - r["low"], "malls": r["malls"],
            "high90": high90, "off": round((1 - r["low"] / high90) * 100) if high90 else 0,
        })
    with _cache_lock:
        _cache.update(key=key, items=items)
    return items


# ---------- 화면 ----------
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ---------- 조회 API ----------
@app.get("/api/meta")
def meta():
    conn = db()
    items = summaries(conn)
    last = conn.execute("SELECT ran_at FROM collect_log ORDER BY id DESC LIMIT 1").fetchone()
    return jsonify(
        products=len(items),
        malls=conn.execute("SELECT COUNT(DISTINCT mall_name) FROM offers").fetchone()[0],
        categories=sorted({i["cat"] for i in items if i["cat"]}),
        brands=sorted({i["brand"] for i in items}),
        last_collected=last["ran_at"] if last else None,
        demo=conn.execute("SELECT COUNT(*) FROM offers WHERE source = 'demo'").fetchone()[0] > 0,
        collecting=_collect_state["running"],
    )


@app.get("/api/products")
def products():
    a = request.args
    q, cat, brand, gender = a.get("q", "").strip().lower(), a.get("cat"), a.get("brand"), a.get("gender")
    items = [
        i for i in summaries(db())
        if (not cat or i["cat"] == cat) and (not brand or i["brand"] == brand)
        and (not gender or i["gender"] == gender)
        and (a.get("sale") != "1" or i["off"] >= SALE_THRESHOLD)
        and (not q or q in f"{i['brand']} {i['name']} {i['code'] or ''}".lower())
    ]
    sort_key = {
        "low": lambda i: i["low"], "off": lambda i: -i["off"],
        "malls": lambda i: -i["malls"], "gap": lambda i: -i["gap"],
    }.get(a.get("sort", "low"), lambda i: i["low"])
    items.sort(key=sort_key)
    limit = min(int(a.get("limit", 60)), 200)
    offset = max(int(a.get("offset", 0)), 0)
    return jsonify(total=len(items), items=items[offset:offset + limit])


@app.get("/api/products/<int:pid>")
def product(pid):
    conn = db()
    item = next((i for i in summaries(conn) if i["id"] == pid), None)
    if item is None:
        return jsonify(error="상품을 찾을 수 없어요"), 404
    offers = conn.execute(
        "SELECT mall_name AS mall, url, price, updated_at FROM offers"
        " WHERE product_id = ? AND in_stock = 1 ORDER BY price", (pid,),
    ).fetchall()
    return jsonify(dict(item, offers=[dict(o) for o in offers], history=service.daily_lowest(conn, pid)))


@app.get("/api/export")
def export():
    """태블릿·휴대폰 단독 실행 화면에서 불러올 수 있는 전체 데이터 파일."""
    conn = db()
    out = []
    for i in summaries(conn):
        offers = conn.execute(
            "SELECT mall_name AS mall, url, price FROM offers WHERE product_id = ? AND in_stock = 1 ORDER BY price",
            (i["id"],),
        ).fetchall()
        out.append({"id": i["id"], "brand": i["brand"], "code": i["code"], "name": i["name"], "cat": i["cat"],
                    "gender": i["gender"], "image": i["image"], "offers": [dict(o) for o in offers],
                    "history": service.daily_lowest(conn, i["id"])})
    res = jsonify(out)
    res.headers["Content-Disposition"] = f"attachment; filename=golf-prices-{date.today().isoformat()}.json"
    return res


# ---------- 최저가 알림 API ----------
@app.post("/api/alerts")
def create_alert():
    body = request.get_json(silent=True) or {}
    email = str(body.get("email", "")).strip().lower()
    try:
        pid, target = int(body.get("product_id")), int(body.get("target_price"))
    except (TypeError, ValueError):
        return jsonify(error="상품과 목표가를 확인해주세요"), 400
    if not EMAIL.match(email) or target <= 0:
        return jsonify(error="이메일과 목표가를 확인해주세요"), 400
    conn = db()
    if not conn.execute("SELECT 1 FROM products WHERE id = ?", (pid,)).fetchone():
        return jsonify(error="상품을 찾을 수 없어요"), 404
    conn.execute("DELETE FROM price_alerts WHERE product_id = ? AND email = ?", (pid, email))
    conn.execute("INSERT INTO price_alerts (product_id, email, target_price) VALUES (?, ?, ?)", (pid, email, target))
    conn.commit()
    service.check_alerts(conn)  # 이미 목표가 이하라면 바로 발송
    return jsonify(ok=True), 201


@app.get("/api/alerts")
def list_alerts():
    email = request.args.get("email", "").strip().lower()
    if not EMAIL.match(email):
        return jsonify(items=[])
    rows = db().execute(
        "SELECT a.id, a.product_id, a.target_price, a.notified_at, p.name, MIN(o.price) AS low"
        " FROM price_alerts a JOIN products p ON p.id = a.product_id"
        " LEFT JOIN offers o ON o.product_id = p.id AND o.in_stock = 1"
        " WHERE a.email = ? GROUP BY a.id ORDER BY a.created_at DESC", (email,),
    ).fetchall()
    return jsonify(items=[dict(r, hit=r["low"] is not None and r["low"] <= r["target_price"]) for r in rows])


@app.delete("/api/alerts/<int:aid>")
def delete_alert(aid):
    email = request.args.get("email", "").strip().lower()
    conn = db()
    conn.execute("DELETE FROM price_alerts WHERE id = ? AND email = ?", (aid, email))
    conn.commit()
    return jsonify(ok=True)


# ---------- 수집 (관리자 수동 실행 + 정기 실행) ----------
_collect_state = {"running": False, "last_result": None}
_collect_lock = threading.Lock()


def run_collect():
    with _collect_lock:
        if _collect_state["running"]:
            return False
        _collect_state["running"] = True

    def work():
        conn = store.connect()
        try:
            _collect_state["last_result"] = service.collect_all(conn)
            log.info("수집 완료: %s", _collect_state["last_result"])
        except Exception:
            log.exception("수집 중 오류")
        finally:
            conn.close()
            _collect_state["running"] = False

    threading.Thread(target=work, daemon=True).start()
    return True


@app.post("/api/admin/collect")
def admin_collect():
    if not ADMIN_TOKEN or request.headers.get("X-Admin-Token") != ADMIN_TOKEN:
        return jsonify(error="관리자 토큰이 필요해요"), 401
    if not service.has_api_keys():
        return jsonify(error="NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 환경변수를 설정하세요"), 400
    if not run_collect():
        return jsonify(error="이미 수집 중이에요"), 409
    return jsonify(ok=True, message="수집을 시작했어요"), 202


@app.get("/api/admin/status")
def admin_status():
    return jsonify(running=_collect_state["running"], last_result=_collect_state["last_result"],
                   api_keys=service.has_api_keys())


def start_scheduler():
    hours = float(os.environ.get("COLLECT_INTERVAL_HOURS", "12"))
    if hours <= 0 or not service.has_api_keys():
        log.info("정기 수집 꺼짐 (API 키 없음 또는 간격 0)")
        return

    def loop():
        while True:
            run_collect()
            time.sleep(hours * 3600)

    threading.Thread(target=loop, daemon=True).start()
    log.info("정기 수집 켜짐: %s시간마다", hours)


if __name__ == "__main__":
    store.connect().close()  # 테이블 생성
    start_scheduler()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
