# 골프웨어 최저가 비교 — 웹 애플리케이션

Flask 서버 하나로 화면 + API + DB(SQLite) + 정기 수집 + 최저가 알림 메일이 돌아갑니다.

## 바로 실행해보기 (API 키 없이)

```
pip install -r requirements.txt
python seed_demo.py      # 가상 브랜드·쇼핑몰 데모 데이터 14개
python app.py            # → http://localhost:8000
```

## 태블릿·휴대폰에서 서버 없이 쓰기

`static/index.html`은 서버가 없으면 같은 기능을 브라우저 안에서 처리합니다(검색·필터·상세·그래프·알림).
알림은 메일 대신 화면에 '도달'로 표시되고, 데이터는 그 기기 브라우저에 저장됩니다.
실제 데이터를 보려면 서버의 `/api/export`를 열어 받은 JSON 파일을 화면 하단 '수집한 데이터 불러오기'에서 고르세요.

## 실제 데이터로 운영하기

1. https://serpapi.com 가입 → API Key 복사 (Google 쇼핑 검색, 무료 250회/월)
2. 데모 데이터 지우기: `python seed_demo.py --clear`
3. 환경변수 설정 후 실행
   ```
   export SERPAPI_KEY=발급받은키
   export ADMIN_TOKEN=아무도모르는긴문자열
   export COLLECT_INTERVAL_HOURS=168   # 주 1회 (1회 수집 = 40회 검색)
   python app.py
   ```
   서버가 켜지면 바로 1회 수집하고, 이후 설정한 간격마다 자동 수집합니다.
   네이버 쇼핑 검색 API는 2026년 7월 31일 종료되어 쓰지 않습니다.
4. 수동 수집: `curl -X POST -H "X-Admin-Token: $ADMIN_TOKEN" localhost:8000/api/admin/collect`
   진행 상태: `curl localhost:8000/api/admin/status`

## 환경변수

| 이름 | 설명 | 기본값 |
|---|---|---|
| `SERPAPI_KEY` | SerpApi(Google 쇼핑) 키 | 없음 (없으면 수집 꺼짐) |
| `MAX_SEARCHES` | 1회 수집당 검색 상한 (요금 보호) | 40 |
| `ADMIN_TOKEN` | 수동 수집 API 보호용 | 없음 (없으면 수동 수집 불가) |
| `BRANDS` | 수집할 브랜드 (쉼표 구분) | 타이틀리스트,왁,테일러메이드,PXG … |
| `CATEGORIES` | 수집할 카테고리 (쉼표 구분) | 폴로,바지,스커트,아우터 |
| `COLLECT_INTERVAL_HOURS` | 자동 수집 간격 (0이면 끔) | 168 (주 1회) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | 알림 메일 발송 | 없음 (없으면 로그만 남김) |
| `DB_PATH` | SQLite 파일 위치 | ./golf.db |
| `PORT` | 서버 포트 | 8000 |

## API

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/meta` | 상품 수, 쇼핑몰 수, 카테고리·브랜드 목록, 마지막 수집 시각 |
| GET | `/api/products?q=&cat=&brand=&gender=&sort=low\|off\|malls\|gap&sale=1` | 상품 목록 (최저가, 판매처 수, 90일 최고가 대비 할인율) |
| GET | `/api/products/<id>` | 상세: 판매처별 가격 + 90일 최저가 이력 |
| POST | `/api/alerts` `{product_id, email, target_price}` | 최저가 알림 등록 |
| GET | `/api/alerts?email=` | 내 알림 목록 |
| DELETE | `/api/alerts/<id>?email=` | 알림 삭제 |
| POST | `/api/admin/collect` (헤더 `X-Admin-Token`) | 수집 시작 |
| GET | `/api/admin/status` | 수집 상태 |

## 구조

```
app.py                  Flask 서버 (화면, API, 스케줄러)
wsgi.py                 운영 서버(gunicorn) 진입점
static/index.html       화면 (검색·필터·상세·가격 그래프·알림)
schema.sql              DB 스키마
collector/google_shopping.py  SerpApi(Google 쇼핑) 클라이언트
collector/matcher.py    상품명 정규화 + 같은 옷 묶기 (품번 우선, 없으면 이름)
collector/store.py      DB 저장, 가격이 바뀔 때만 이력 추가
collector/service.py    수집 실행, 일별 최저가 계산, 알림 메일
seed_demo.py            데모 데이터 넣기/지우기
run_collect.py          서버 없이 수집만 실행 (cron용)
tests/test_pipeline.py  테스트: python -m tests.test_pipeline
Dockerfile              배포용
```

## 인터넷에 배포하기

Docker를 지원하는 곳(Render, Railway, Fly.io, AWS Lightsail 등)에 그대로 올릴 수 있습니다.
`/data`를 영구 볼륨으로 연결해야 재시작해도 DB가 남습니다.

```
docker build -t golf-price .
docker run -p 8000:8000 -v golf-data:/data \
  -e SERPAPI_KEY=... -e ADMIN_TOKEN=... golf-price
```

## 다음 단계

- `collector/matcher.py`의 `BRAND_ALIASES`에 다룰 브랜드 표기를 채우세요. 매칭 품질이 곧 사이트 품질입니다.
- 쿠팡 파트너스 등 제휴 링크로 `offers.url`을 바꾸면 수익화가 됩니다.
- 전문몰 크롤링은 `store.save_item()`에 같은 형식(title, lprice, productId, mallName, link)으로 넘기고 `source="crawl:사이트명"`으로 저장하세요. robots.txt와 이용약관을 먼저 확인하세요.
- 상품이 수천 개를 넘으면 SQLite → PostgreSQL로 옮기세요.
