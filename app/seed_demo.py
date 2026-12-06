"""API 키 없이 화면을 확인할 수 있게 가상 브랜드·쇼핑몰 데모 데이터를 넣는다.
실제 수집을 시작하기 전에 `python seed_demo.py --clear`로 지우세요.
"""
import random
import sys
from datetime import date, timedelta

from collector import store

MALLS = ["그린몰", "티샷스토어", "필드아울렛", "골프마켓", "스윙샵"]
DEMO = [  # 브랜드, 품번, 상품명, 카테고리, 성별, 판매처별 현재가, 시즌오프 여부
    ("Fairway Lab", "FLMPL2401", "Fairway Lab 남성 쿨링 반팔 폴로", "폴로", "남성", [189000, 171000, 179000, 184000], 1),
    ("Fairway Lab", "FLWSK2410", "Fairway Lab 여성 플리츠 큘롯 스커트", "스커트", "여성", [158000, 149000, 162000], 0),
    ("Birdie Club", "BCMPT2422", "Birdie Club 남성 4웨이 스트레치 팬츠", "바지", "남성", [219000, 199000, 205000, 214000, 229000], 1),
    ("Birdie Club", "BCWPL2405", "Birdie Club 여성 모크넥 긴팔 티셔츠", "티셔츠", "여성", [129000, 119000], 0),
    ("Linksmen", "LKMOT2433", "Linksmen 남성 경량 방풍 자켓", "아우터", "남성", [289000, 259000, 268000], 1),
    ("Linksmen", "LKWVT2402", "Linksmen 여성 퀼팅 패딩 베스트", "아우터", "여성", [239000, 229000, 249000, 236000], 0),
    ("Teebox", "TBMKN2411", "Teebox 남성 하프집업 니트", "니트", "남성", [198000, 176000, 189000], 1),
    ("Teebox", "TBUPL2420", "Teebox 공용 로고 피케 폴로", "폴로", "공용", [99000, 92000, 95000, 89000, 97000], 0),
    ("Back Nine", "BNMST2407", "Back Nine 남성 테크 반바지", "반바지", "남성", [119000, 109000], 0),
    ("Back Nine", "BNWSK2415", "Back Nine 여성 랩 스커트", "스커트", "여성", [169000, 152000, 158000], 1),
    ("Fairway Lab", "FLMOT2444", "Fairway Lab 남성 기모 패딩 점퍼", "아우터", "남성", [399000, 359000, 372000, 389000], 1),
    ("Birdie Club", "BCWPT2431", "Birdie Club 여성 기모 조거 팬츠", "바지", "여성", [189000, 179000, 184000], 0),
    ("Teebox", "TBWPL2409", "Teebox 여성 민소매 폴로", "폴로", "여성", [109000, 89000, 99000], 1),
    ("Linksmen", "LKMPT2418", "Linksmen 남성 코듀로이 팬츠", "바지", "남성", [209000, 199000], 0),
]


def clear(conn):
    conn.execute("DELETE FROM price_alerts WHERE product_id IN (SELECT product_id FROM offers WHERE source='demo')")
    conn.execute("DELETE FROM price_history WHERE offer_id IN (SELECT id FROM offers WHERE source='demo')")
    pids = [r[0] for r in conn.execute("SELECT DISTINCT product_id FROM offers WHERE source='demo'")]
    conn.execute("DELETE FROM offers WHERE source='demo'")
    conn.executemany(
        "DELETE FROM products WHERE id = ? AND NOT EXISTS (SELECT 1 FROM offers WHERE product_id = ?)",
        [(p, p) for p in pids],
    )
    conn.commit()


def seed(conn):
    clear(conn)
    rnd = random.Random(7)
    today = date.today()
    for i, (brand, code, name, cat, gender, prices, sale) in enumerate(DEMO):
        pid = conn.execute(
            "INSERT INTO products (match_key, brand, style_code, name, category, gender) VALUES (?,?,?,?,?,?)",
            (f"{brand}|code|{code}", brand, code, name, cat, gender),
        ).lastrowid
        for j, price in enumerate(prices):
            mall = MALLS[(i + j) % len(MALLS)]
            oid = conn.execute(
                "INSERT INTO offers (product_id, mall_name, source, source_id, title, url, price)"
                " VALUES (?,?,?,?,?,?,?)",
                (pid, mall, "demo", f"{code}-{j}", name, f"https://example.com/{code}/{j}", price),
            ).lastrowid
            # 90일치 이력: 가격은 가끔씩만 바뀌고, 시즌오프 상품은 최근에 크게 내려감
            cur, last = round(price * 1.04, -3), None
            for d in range(89, -1, -1):
                if rnd.random() < 0.07:
                    cur = round(price * (1 + rnd.random() * 0.08), -3)
                p = cur
                if sale:
                    p = round(price * 1.3, -3) if d > 24 else round(price * 1.12, -3) if d > 10 else cur
                if d == 0:
                    p = price
                if p != last:
                    conn.execute("INSERT INTO price_history (offer_id, price, seen_at) VALUES (?,?,?)",
                                 (oid, p, (today - timedelta(days=d)).isoformat() + " 09:00:00"))
                    last = p
    conn.commit()


if __name__ == "__main__":
    c = store.connect()
    if "--clear" in sys.argv:
        clear(c)
        print("데모 데이터를 지웠어요.")
    else:
        seed(c)
        print(f"데모 상품 {len(DEMO)}개를 넣었어요. python app.py 로 실행하세요.")
