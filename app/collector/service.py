"""수집 실행, 가격 이력 계산, 최저가 알림 발송 — 웹 서버와 CLI가 함께 쓰는 로직."""
import logging
import os
import smtplib
from collections import Counter
from datetime import date, timedelta
from email.message import EmailMessage

from . import google_shopping, store

log = logging.getLogger("golf")

# 브랜드 × 카테고리 = 수집 1번에 쓰는 검색 횟수 (무료 요금제: 한 달 250회)
BRANDS = os.environ.get(
    "BRANDS", "타이틀리스트,왁,테일러메이드,PXG,말본,지포어,제이린드버그,캘러웨이,풋조이,까스텔바작"
).split(",")
CATEGORIES = os.environ.get("CATEGORIES", "폴로,바지,스커트,아우터").split(",")
MAX_SEARCHES = int(os.environ.get("MAX_SEARCHES", "40"))  # 1회 수집당 검색 상한 (요금 보호)


def has_api_keys() -> bool:
    return bool(os.environ.get("SERPAPI_KEY"))


def collect_all(conn) -> dict:
    """브랜드×카테고리로 Google 쇼핑을 검색해 저장. 끝나면 알림 확인까지."""
    stats = Counter()
    queries = [(b.strip(), c.strip()) for b in BRANDS if b.strip() for c in CATEGORIES if c.strip()]
    if len(queries) > MAX_SEARCHES:
        log.warning("검색어 %d개 중 상한 %d개만 실행", len(queries), MAX_SEARCHES)
    for brand, cat in queries[:MAX_SEARCHES]:
        query = f"{brand} 골프 {cat}"
        stats["searches"] += 1
        try:
            for r in google_shopping.search(query):
                item = google_shopping.to_item(r, brand, cat)
                if item is None:
                    stats["skipped"] += 1  # 옷이 아니거나 가격 없음
                    continue
                stats[store.save_item(conn, item, source="google")] += 1
            conn.commit()
        except Exception as e:  # 한 검색어 실패로 전체가 멈추지 않게
            log.warning("수집 실패 %s: %s", query, e)
            stats["error"] += 1
    conn.execute(
        "INSERT INTO collect_log (new_count, changed_count, same_count, error_count) VALUES (?, ?, ?, ?)",
        (stats["new"], stats["price_changed"], stats["same"], stats["error"]),
    )
    conn.commit()
    stats["alerts_sent"] = check_alerts(conn)
    return dict(stats)


def daily_lowest(conn, product_id: int, days: int = 90) -> list[list]:
    """판매처별 가격 이력을 날짜별로 이어 붙여, 그날의 최저가 시계열을 만든다.
    (가격은 바뀔 때만 기록되므로 그 사이 날짜는 직전 가격으로 채움)"""
    rows = conn.execute(
        "SELECT h.offer_id, date(h.seen_at) AS d, h.price FROM price_history h"
        " JOIN offers o ON o.id = h.offer_id WHERE o.product_id = ? ORDER BY h.seen_at",
        (product_id,),
    ).fetchall()
    if not rows:
        return []
    start = date.today() - timedelta(days=days - 1)
    events: dict[int, list] = {}
    for r in rows:
        events.setdefault(r["offer_id"], []).append((r["d"], r["price"]))
    series, idx, cur = [], {k: 0 for k in events}, {}
    first_day = min(date.fromisoformat(r["d"]) for r in rows)
    day = min(start, first_day)
    while day <= date.today():
        ds = day.isoformat()
        for oid, ev in events.items():
            while idx[oid] < len(ev) and ev[idx[oid]][0] <= ds:
                cur[oid] = ev[idx[oid]][1]
                idx[oid] += 1
        if day >= start and cur:
            series.append([ds, min(cur.values())])
        day += timedelta(days=1)
    return series


def check_alerts(conn) -> int:
    """목표가 이하로 내려간 상품의 알림을 보내고 발송 시각 기록."""
    hits = conn.execute(
        "SELECT a.id, a.email, a.target_price, p.name, MIN(o.price) AS low"
        " FROM price_alerts a JOIN products p ON p.id = a.product_id"
        " JOIN offers o ON o.product_id = p.id AND o.in_stock = 1"
        " WHERE a.notified_at IS NULL GROUP BY a.id HAVING low <= a.target_price"
    ).fetchall()
    for h in hits:
        send_mail(h["email"], f"[골프웨어 최저가] {h['name']} 목표가 도달",
                  f"{h['name']}\n현재 최저가 {h['low']:,}원 (목표 {h['target_price']:,}원)")
        conn.execute("UPDATE price_alerts SET notified_at = CURRENT_TIMESTAMP WHERE id = ?", (h["id"],))
    conn.commit()
    return len(hits)


def send_mail(to: str, subject: str, body: str) -> None:
    """SMTP_HOST 등이 설정돼 있으면 메일 발송, 없으면 로그만 남김."""
    host = os.environ.get("SMTP_HOST")
    if not host:
        log.info("메일(미발송, SMTP 미설정) → %s: %s", to, subject)
        return
    msg = EmailMessage()
    msg["From"] = os.environ.get("SMTP_FROM", os.environ.get("SMTP_USER", ""))
    msg["To"], msg["Subject"] = to, subject
    msg.set_content(body)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587"))) as s:
        s.starttls()
        if os.environ.get("SMTP_USER"):
            s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
        s.send_message(msg)
