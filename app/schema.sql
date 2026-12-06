-- 골프복 가격비교 DB 스키마 (SQLite로 시작, PostgreSQL로 그대로 옮길 수 있게 작성)

-- 같은 옷 하나 = product 한 행 (쇼핑몰이 달라도 하나로 묶임)
CREATE TABLE IF NOT EXISTS products (
    id           INTEGER PRIMARY KEY,
    match_key    TEXT NOT NULL UNIQUE,   -- 브랜드+품번(또는 정규화된 이름)으로 만든 매칭 키
    brand        TEXT NOT NULL,
    style_code   TEXT,                   -- 품번 (있으면 매칭 정확도가 가장 높음)
    name         TEXT NOT NULL,
    category     TEXT,                   -- 폴로, 바지, 아우터, 스커트 ...
    gender       TEXT,                   -- 남성 / 여성 / 공용
    image_url    TEXT,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 판매처별 상품 (쇼핑몰 A의 그 옷, 쇼핑몰 B의 그 옷 ...)
CREATE TABLE IF NOT EXISTS offers (
    id           INTEGER PRIMARY KEY,
    product_id   INTEGER NOT NULL REFERENCES products(id),
    mall_name    TEXT NOT NULL,
    source       TEXT NOT NULL,          -- naver, coupang, crawl:<사이트> ...
    source_id    TEXT NOT NULL,          -- 원본 상품 ID
    title        TEXT NOT NULL,          -- 쇼핑몰에 올라온 원래 상품명
    url          TEXT NOT NULL,
    price        INTEGER NOT NULL,       -- 현재가 (원)
    in_stock     INTEGER NOT NULL DEFAULT 1,
    updated_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source, source_id)
);

-- 가격 이력: 가격이 바뀔 때만 한 줄씩 추가 (그래프, 시즌오프 할인 감지용)
CREATE TABLE IF NOT EXISTS price_history (
    id           INTEGER PRIMARY KEY,
    offer_id     INTEGER NOT NULL REFERENCES offers(id),
    price        INTEGER NOT NULL,
    seen_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 최저가 알림
CREATE TABLE IF NOT EXISTS price_alerts (
    id           INTEGER PRIMARY KEY,
    product_id   INTEGER NOT NULL REFERENCES products(id),
    email        TEXT NOT NULL,
    target_price INTEGER NOT NULL,
    notified_at  TEXT,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 수집 실행 기록 (마지막 갱신 시각 표시용)
CREATE TABLE IF NOT EXISTS collect_log (
    id            INTEGER PRIMARY KEY,
    new_count     INTEGER, changed_count INTEGER, same_count INTEGER, error_count INTEGER,
    ran_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_offers_product ON offers(product_id);
CREATE INDEX IF NOT EXISTS idx_history_offer ON price_history(offer_id, seen_at);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand, category);
