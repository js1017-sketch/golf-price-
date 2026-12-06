"""DB → 정적 JSON 파일 (GitHub Pages 웹페이지가 읽는 data/products.json).

    python export_static.py ../data/products.json
"""
import json
import sys
from datetime import datetime, timedelta, timezone

from collector import service, store


def build(conn) -> dict:
    items = []
    rows = conn.execute(
        "SELECT p.id, p.brand, p.style_code, p.name, p.category, p.gender, p.image_url"
        " FROM products p WHERE EXISTS (SELECT 1 FROM offers o WHERE o.product_id = p.id AND o.in_stock = 1)"
    ).fetchall()
    for p in rows:
        offers = conn.execute(
            "SELECT mall_name AS mall, url, price FROM offers WHERE product_id = ? AND in_stock = 1 ORDER BY price",
            (p["id"],),
        ).fetchall()
        items.append({
            "id": p["id"], "brand": p["brand"], "code": p["style_code"], "name": p["name"],
            "cat": p["category"], "gender": p["gender"], "image": p["image_url"],
            "offers": [dict(o) for o in offers], "history": service.daily_lowest(conn, p["id"]),
        })
    kst = datetime.now(timezone(timedelta(hours=9)))
    return {"generated_at": kst.strftime("%Y-%m-%d %H:%M"), "items": items}


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "products.json"
    data = build(store.connect())
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"상품 {len(data['items'])}개 → {out}")
