"""쇼핑몰마다 다르게 적힌 상품명을 정규화해서 '같은 옷'끼리 묶는 로직."""
import html
import re
import unicodedata

# 브랜드 표기 통일 (영문/한글/약칭) — 다룰 브랜드에 맞게 채우세요
BRAND_ALIASES = {
    "타이틀리스트": "Titleist", "titleist": "Titleist",
    "pxg": "PXG", "피엑스지": "PXG",
    "말본": "Malbon", "malbon": "Malbon", "malbon golf": "Malbon",
    "지포어": "G/FORE", "g/fore": "G/FORE", "gfore": "G/FORE",
    "제이린드버그": "J.Lindeberg", "j.lindeberg": "J.Lindeberg", "jlindeberg": "J.Lindeberg",
    "파리게이츠": "PEARLY GATES", "pearly gates": "PEARLY GATES",
    "왁골프": "WAAC", "왁 골프": "WAAC", "waac": "WAAC", "왁": "WAAC",
    "테일러메이드": "TaylorMade", "taylormade": "TaylorMade", "taylor made": "TaylorMade",
    "캘러웨이": "Callaway", "callaway": "Callaway",
    "풋조이": "FootJoy", "footjoy": "FootJoy",
    "까스텔바작": "CASTELBAJAC", "castelbajac": "CASTELBAJAC",
}

CATEGORY_WORDS = {
    "폴로": ["폴로", "polo", "카라티", "피케"],
    "티셔츠": ["티셔츠", "반팔티", "긴팔티", "t-shirt", "모크넥", "하이넥"],
    "바지": ["바지", "팬츠", "pants", "슬랙스", "조거"],
    "반바지": ["반바지", "쇼츠", "shorts"],
    "스커트": ["스커트", "skirt", "치마", "큘롯"],
    "아우터": ["자켓", "재킷", "점퍼", "바람막이", "베스트", "조끼", "패딩", "jacket", "vest"],
    "니트": ["니트", "스웨터", "가디건", "knit"],
}

# 사이즈·색상·광고 문구는 매칭 키에서 빼야 같은 옷끼리 묶임
NOISE = re.compile(
    r"\[[^\]]*\]|\([^)]*\)|무료배송|정품|당일발송|국내배송|신상|best|new|골프웨어|골프|golf|"
    r"\b(xxs|xs|s|m|l|xl|xxl|2xl|3xl)\b|\b\d{2,3}(호|cm)?\b|"
    r"블랙|화이트|네이비|그레이|베이지|레드|블루|그린|핑크|아이보리|black|white|navy|grey|gray",
    re.IGNORECASE,
)

# 품번 패턴: 영문+숫자 섞인 6자 이상 토큰 (예: TKPMS2412, GMPA24-301)
STYLE_CODE = re.compile(r"\b(?=[A-Z0-9-]*\d)(?=[A-Z0-9-]*[A-Z])[A-Z0-9][A-Z0-9-]{5,}\b")


def clean_title(raw: str) -> str:
    """네이버 API 제목의 <b> 태그, HTML 엔티티, 전각문자 정리."""
    text = re.sub(r"<[^>]+>", "", raw or "")
    text = html.unescape(text)
    return unicodedata.normalize("NFKC", text).strip()


def normalize_brand(brand: str, title: str = "") -> str:
    for cand in (brand or "", title):
        low = cand.lower()
        for alias, canon in BRAND_ALIASES.items():
            if alias in low:
                return canon
    return (brand or "기타").strip() or "기타"


def guess_category(title: str) -> str | None:
    low = title.lower()
    for cat, words in CATEGORY_WORDS.items():
        if any(w in low for w in words):
            return cat
    return None


def guess_gender(title: str) -> str:
    if re.search(r"여성|우먼|women|레이디|lady", title, re.I):
        return "여성"
    if re.search(r"남성|맨즈|men'?s|\bmen\b", title, re.I):
        return "남성"
    return "공용"


def extract_style_code(title: str) -> str | None:
    m = STYLE_CODE.search(title.upper())
    return m.group(0).replace("-", "") if m else None


def name_signature(title: str, brand: str) -> str:
    """품번이 없을 때 쓰는 이름 기반 키: 잡음 제거 후 단어 정렬."""
    text = NOISE.sub(" ", title.lower())
    for alias in [a for a, c in BRAND_ALIASES.items() if c == brand] + [brand.lower()]:
        text = text.replace(alias.lower(), " ")
    words = sorted(set(re.findall(r"[0-9a-z가-힣]+", text)))
    return " ".join(w for w in words if len(w) > 1)


def match_key(title: str, brand: str) -> tuple[str, str | None]:
    """(매칭 키, 품번) 반환. 품번이 있으면 품번 기준, 없으면 이름 기준."""
    code = extract_style_code(title)
    if code:
        return f"{brand}|code|{code}", code
    return f"{brand}|name|{name_signature(title, brand)}", None
