"""SerpApi(Google 쇼핑) 클라이언트 — 표준 라이브러리만 사용.

키 발급: https://serpapi.com 가입 → Dashboard의 API Key
환경변수 SERPAPI_KEY 에 넣어서 사용하세요. 무료 요금제는 한 달 250회 검색입니다.
"""
import json
import os
import urllib.parse
import urllib.request

API_URL = "https://serpapi.com/search.json"

# 제목에 이런 말이 있으면 옷이 아니므로 제외
NOT_APPAREL = [
    "골프공", "골프볼", "드라이버", "아이언", "웨지", "퍼터", "우드", "유틸리티", "샤프트", "그립",
    "헤드커버", "캐디백", "골프백", "보스턴백", "거리측정기", "티꽂이", "볼마커", "장갑", "골프화", "슈즈",
    "golf ball", "driver", "iron", "wedge", "putter", "shaft", "headcover", "bag", "glove", "shoe",
]


def search(query: str) -> list[dict]:
    """Google 쇼핑 검색 1회 (= SerpApi 검색 1회 차감)."""
    params = urllib.parse.urlencode({
        "engine": "google_shopping", "q": query, "gl": "kr", "hl": "ko",
        "google_domain": "google.co.kr", "api_key": os.environ["SERPAPI_KEY"],
    })
    with urllib.request.urlopen(f"{API_URL}?{params}", timeout=60) as res:
        data = json.loads(res.read().decode("utf-8"))
    if data.get("error"):
        raise RuntimeError(data["error"])
    return data.get("shopping_results", [])


def is_apparel(title: str) -> bool:
    low = title.lower()
    return not any(w in low for w in NOT_APPAREL)


def to_item(r: dict, brand: str, category: str) -> dict | None:
    """SerpApi 결과 1개 → 저장용 공통 형식. 가격·판매처가 없거나 옷이 아니면 None."""
    title, price, mall = r.get("title"), r.get("extracted_price"), r.get("source")
    if not title or price is None or not mall or not is_apparel(title):
        return None
    thumbs = r.get("thumbnails") or []
    image = next((t for t in thumbs if t.startswith("https://")), None) or r.get("thumbnail")
    pid = r.get("product_id") or title
    return {
        "title": title, "brand": brand, "cat_hint": category,
        "lprice": int(round(float(price))),
        "productId": f"{pid}:{mall}",          # 같은 상품이라도 판매처마다 따로
        "mallName": mall,
        "link": r.get("product_link") or r.get("link") or "",
        "image": image,
    }
