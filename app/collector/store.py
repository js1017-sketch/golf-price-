"""수집한 상품을 DB에 저장: 매칭 → 상품/판매처 upsert → 가격이 바뀌면 이력 추가."""
import os
import sqlite3
from pathlib import Path

from . import matcher

ROOT = Path(__file__).resolve().parent.parent


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    db_path = db_path or os.environ.get("DB_PATH") or ROOT / "golf.db"
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    return conn


def save_item(conn: sqlite3.Connection, item: dict, source: str = "google") -> str:
    """item 하나 저장 (title, brand, lprice, productId, mallName, link, image). 반환값: 'new' | 'price_changed' | 'same'."""
    title = matcher.clean_title(item["title"])
    brand = matcher.normalize_brand(item.get("brand") or item.get("maker", ""), title)
    key, code = matcher.match_key(title, brand)

    row = conn.execute("SELECT id FROM products WHERE match_key = ?", (key,)).fetchone()
    if row:
        product_id = row["id"]
        if item.get("image"):  # 사진이 없던 상품이면 채워 넣기
            conn.execute("UPDATE products SET image_url = COALESCE(image_url, ?) WHERE id = ?", (item["image"], product_id))
    else:
        product_id = conn.execute(
            "INSERT INTO products (match_key, brand, style_code, name, category, gender, image_url)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (key, brand, code, title, matcher.guess_category(title) or item.get("cat_hint"),
             matcher.guess_gender(title), item.get("image")),
        ).lastrowid

    price = int(item["lprice"])
    source_id = str(item["productId"])
    offer = conn.execute(
        "SELECT id, price FROM offers WHERE source = ? AND source_id = ?", (source, source_id)
    ).fetchone()

    if offer is None:
        offer_id = conn.execute(
            "INSERT INTO offers (product_id, mall_name, source, source_id, title, url, price)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (product_id, item.get("mallName") or "기타", source, source_id, title, item["link"], price),
        ).lastrowid
        status = "new"
    else:
        offer_id = offer["id"]
        status = "same" if offer["price"] == price else "price_changed"
        conn.execute(
            "UPDATE offers SET price = ?, title = ?, url = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (price, title, item["link"], offer_id),
        )

    if status != "same":
        conn.execute("INSERT INTO price_history (offer_id, price) VALUES (?, ?)", (offer_id, price))
    return status
