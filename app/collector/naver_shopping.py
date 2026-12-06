"""네이버 쇼핑 검색 API 클라이언트 (표준 라이브러리만 사용).

키 발급: https://developers.naver.com → 애플리케이션 등록 → '검색' API 선택
환경변수 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET 에 넣어서 사용하세요.
"""
import json
import os
import time
import urllib.parse
import urllib.request

API_URL = "https://openapi.naver.com/v1/search/shop.json"


def search(query: str, start: int = 1, display: int = 100, sort: str = "sim") -> dict:
    params = urllib.parse.urlencode(
        {"query": query, "display": display, "start": start, "sort": sort}
    )
    req = urllib.request.Request(
        f"{API_URL}?{params}",
        headers={
            "X-Naver-Client-Id": os.environ["NAVER_CLIENT_ID"],
            "X-Naver-Client-Secret": os.environ["NAVER_CLIENT_SECRET"],
        },
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))


def search_all(query: str, max_items: int = 300, pause: float = 0.2):
    """여러 페이지를 돌며 상품을 모음 (start는 1~1000 범위)."""
    start = 1
    while start <= min(max_items, 1000):
        data = search(query, start=start)
        items = data.get("items", [])
        if not items:
            break
        yield from items
        start += len(items)
        time.sleep(pause)  # 호출 한도 배려
