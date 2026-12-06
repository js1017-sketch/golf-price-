# 골프웨어 최저가 비교

- **웹페이지**: https://js1017-sketch.github.io/golf-price-/
  갤럭시 탭·휴대폰 크롬에서 바로 열려요.
- **실제 가격 자동 수집**: GitHub Actions가 매일 06:17, 18:17(한국 시간)에 네이버 쇼핑에서
  타이틀리스트·왁·테일러메이드·PXG·말본·지포어·제이린드버그·캘러웨이·풋조이·까스텔바작 골프웨어의
  가격과 상품 사진을 모아 `data/products.json`에 저장하고, 웹페이지가 이 파일을 읽어요.
- **전체 앱 (Flask 서버 버전)**: [`app/`](app/) — 실행 방법은 [app/README.md](app/README.md).

## 자동 수집 켜기 (처음 한 번)

1. https://developers.naver.com → Application → 애플리케이션 등록
   - 사용 API: **검색**
   - 환경: **WEB 설정**, 웹 서비스 URL에 `https://js1017-sketch.github.io`
2. 발급된 **Client ID**, **Client Secret**을 저장소 **Settings → Secrets and variables → Actions → New repository secret** 에
   `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` 이름으로 등록
3. **Actions** 탭 → **가격 수집** → **Run workflow** 로 첫 수집 실행 (몇 분 걸려요)

수집 전에는 웹페이지에 가상 브랜드 데모 데이터가 보입니다.

## 브랜드·카테고리 바꾸기

`.github/workflows/collect.yml`의 `env:`에 아래처럼 추가하세요.

```yaml
      BRANDS: 타이틀리스트 골프웨어,왁 골프웨어,테일러메이드 골프웨어
      CATEGORIES: 폴로,바지,스커트,아우터
```

새 브랜드는 `app/collector/matcher.py`의 `BRAND_ALIASES`에 한글·영문 표기도 추가하면 묶임이 정확해져요.

루트의 `index.html`은 `app/static/index.html`과 같은 파일입니다. 화면을 고치면 둘 다 갱신하세요.
