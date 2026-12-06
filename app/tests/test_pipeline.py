"""API 키 없이 돌아가는 테스트: 매칭·저장·이력·웹 API·알림.

    python -m tests.test_pipeline
"""
import os
import tempfile

from collector import service, store

FAKE_ITEMS = [
    # 같은 옷(품번 TKPMS2412) — 쇼핑몰 3곳, 제목 표기가 제각각
    {"title": "<b>타이틀리스트</b> 남성 반팔 폴로 TKPMS2412 네이비 L", "brand": "타이틀리스트",
     "lprice": "189000", "productId": "1001", "mallName": "그린몰", "link": "https://a.example/1"},
    {"title": "[정품] Titleist 남성 폴로셔츠 TKPMS2412 (100)", "brand": "",
     "lprice": "171000", "productId": "1002", "mallName": "티샷스토어", "link": "https://b.example/2"},
    {"title": "타이틀리스트 맨즈 피케 폴로 TKPMS-2412 무료배송", "brand": "Titleist",
     "lprice": "179000", "productId": "1003", "mallName": "필드아울렛", "link": "https://c.example/3"},
    # 품번 없는 상품 — 이름 기반 매칭 (색·사이즈만 다름 → 같은 상품)
    {"title": "말본 골프 여성 플리츠 스커트 블랙 S", "brand": "말본",
     "lprice": "158000", "productId": "2001", "mallName": "그린몰", "link": "https://a.example/4"},
    {"title": "Malbon 여성 플리츠 스커트 화이트 M 무료배송", "brand": "",
     "lprice": "149000", "productId": "2002", "mallName": "골프마켓", "link": "https://d.example/5"},
]


def test_matching_and_store():
    conn = store.connect(":memory:")
    assert [store.save_item(conn, i) for i in FAKE_ITEMS] == ["new"] * 5
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 2

    assert store.save_item(conn, FAKE_ITEMS[0]) == "same"
    assert store.save_item(conn, dict(FAKE_ITEMS[0], lprice="165000")) == "price_changed"
    assert conn.execute("SELECT COUNT(*) FROM price_history").fetchone()[0] == 6

    pid = conn.execute("SELECT id FROM products WHERE style_code='TKPMS2412'").fetchone()[0]
    hist = service.daily_lowest(conn, pid)
    assert hist[-1][1] == 165000
    print("매칭·저장·이력 OK")


def test_web_api():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    os.environ["DB_PATH"] = tmp
    os.environ["ADMIN_TOKEN"] = "secret"
    import seed_demo
    import app as webapp
    webapp.ADMIN_TOKEN = "secret"
    seed_demo.seed(store.connect())
    c = webapp.app.test_client()

    assert c.get("/").status_code == 200
    meta = c.get("/api/meta").get_json()
    assert meta["products"] == 14 and meta["demo"] and "폴로" in meta["categories"]

    r = c.get("/api/products?sort=low").get_json()
    prices = [i["low"] for i in r["items"]]
    assert r["total"] == 14 and prices == sorted(prices)
    sale = c.get("/api/products?sale=1").get_json()["items"]
    assert sale and all(i["off"] >= 10 for i in sale)
    assert all(i["cat"] == "스커트" for i in c.get("/api/products?cat=스커트").get_json()["items"])
    assert c.get("/api/products?q=FLMPL2401").get_json()["total"] == 1

    pid = r["items"][0]["id"]
    d = c.get(f"/api/products/{pid}").get_json()
    assert len(d["history"]) == 90 and d["offers"][0]["price"] == d["low"]
    assert c.get("/api/products/99999").status_code == 404

    # 알림: 잘못된 입력 거부, 목표가가 현재가 이상이면 즉시 발송 처리
    assert c.post("/api/alerts", json={"product_id": pid, "email": "bad", "target_price": 1}).status_code == 400
    assert c.post("/api/alerts", json={"product_id": pid, "email": "me@test.com", "target_price": d["low"]}).status_code == 201
    a = c.get("/api/alerts?email=me@test.com").get_json()["items"]
    assert len(a) == 1 and a[0]["hit"] and a[0]["notified_at"]
    c.delete(f"/api/alerts/{a[0]['id']}?email=other@test.com")  # 다른 이메일로는 못 지움
    assert len(c.get("/api/alerts?email=me@test.com").get_json()["items"]) == 1
    c.delete(f"/api/alerts/{a[0]['id']}?email=me@test.com")
    assert c.get("/api/alerts?email=me@test.com").get_json()["items"] == []

    ex = c.get("/api/export").get_json()
    assert len(ex) == 14 and all(p["offers"] and len(p["history"]) == 90 for p in ex)
    assert c.post("/api/admin/collect").status_code == 401
    os.unlink(tmp)
    print("웹 API OK")


def test_real_brands_and_static_export():
    from collector import matcher
    import export_static
    assert matcher.normalize_brand("왁", "") == "WAAC"
    assert matcher.normalize_brand("", "테일러메이드 남성 골프 폴로") == "TaylorMade"
    assert matcher.normalize_brand("Titleist", "") == "Titleist"
    from collector import google_shopping as gs
    polo = {"title": "타이틀리스트 남성 투어 폴로 TKPMS2412", "product_id": "123", "source": "그린몰",
            "extracted_price": 171000.0, "product_link": "https://www.google.com/search?prds=catalogid:123",
            "thumbnails": ["https://encrypted-tbn0.gstatic.com/shopping?q=x"], "thumbnail": "https://serpapi.com/x.webp"}
    item = gs.to_item(polo, "타이틀리스트", "폴로")
    assert item["lprice"] == 171000 and item["mallName"] == "그린몰" and item["productId"] == "123:그린몰"
    assert item["image"].startswith("https://encrypted-tbn0") and item["cat_hint"] == "폴로"
    assert gs.to_item(dict(polo, title="타이틀리스트 프로V1 골프공"), "타이틀리스트", "폴로") is None
    assert gs.to_item(dict(polo, extracted_price=None), "타이틀리스트", "폴로") is None
    conn0 = store.connect(":memory:")
    store.save_item(conn0, gs.to_item(dict(polo, title="왁 여성 케이블 니트"), "왁", "아우터"))
    row = conn0.execute("SELECT brand, category FROM products").fetchone()
    assert (row["brand"], row["category"]) == ("WAAC", "니트")  # 제목에서 찾은 카테고리 우선

    conn = store.connect(":memory:")
    item = dict(FAKE_ITEMS[0], image="https://shopping-phinf.pstatic.net/test.jpg")
    store.save_item(conn, item)
    data = export_static.build(conn)
    assert data["generated_at"] and data["items"][0]["image"].startswith("https://")
    print("실제 브랜드·사진·정적 내보내기 OK")


if __name__ == "__main__":
    test_matching_and_store()
    test_web_api()
    test_real_brands_and_static_export()
    print("모든 테스트 통과")
