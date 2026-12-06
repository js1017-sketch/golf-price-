# 골프웨어 최저가 비교

- **웹페이지**: https://js1017-sketch.github.io/golf-price-/
  갤럭시 탭·휴대폰 크롬에서 바로 열려요.
- **실제 가격 자동 수집**: GitHub Actions가 매주 월요일 06:17(한국 시간)에 Google 쇼핑(SerpApi)에서
  타이틀리스트·왁·테일러메이드·PXG·말본·지포어·제이린드버그·캘러웨이·풋조이·까스텔바작 골프웨어의
  가격과 상품 사진을 모아 `data/products.json`에 저장하고, 웹페이지가 이 파일을 읽어요.
- **전체 앱 (Flask 서버 버전)**: [`app/`](app/) — 실행 방법은 [app/README.md](app/README.md).

> 네이버 쇼핑 검색 API는 2026년 7월 31일 종료되어 쓰지 않습니다.

## 자동 수집 켜기 (처음 한 번)

1. https://serpapi.com 가입 → Dashboard에서 **API Key** 복사 (무료: 한 달 250회 검색)
2. 저장소 **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `SERPAPI_KEY`, Secret: 복사한 API Key
3. **Actions** 탭 → **가격 수집** → **Run workflow** 로 첫 수집 실행 (몇 분 걸려요)

수집 전에는 웹페이지에 가상 브랜드 데모 데이터가 보입니다.

## 검색 횟수 (무료 한도 250회/월)

- 1회 수집 = 브랜드 10개 × 카테고리 4개 = **40회** 검색
- 주 1회 자동 수집 → 한 달 약 160~200회. 수동 실행(Run workflow)도 1회당 40회를 써요.
- 수집 1회당 상한은 워크플로의 `MAX_SEARCHES`(기본 40)로 막아 둬서, 설정을 잘못 바꿔도 한 번에 그 이상은 쓰지 않아요.

## 브랜드·카테고리 바꾸기

`.github/workflows/collect.yml`의 `env:`에 추가하세요. 검색 횟수 = 브랜드 수 × 카테고리 수입니다.

```yaml
      BRANDS: 타이틀리스트,왁,테일러메이드
      CATEGORIES: 폴로,바지,스커트,아우터
```

새 브랜드는 `app/collector/matcher.py`의 `BRAND_ALIASES`에 한글·영문 표기도 추가하면 묶임이 정확해져요.

루트의 `index.html`은 `app/static/index.html`과 같은 파일입니다. 화면을 고치면 둘 다 갱신하세요.
