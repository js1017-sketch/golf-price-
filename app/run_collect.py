"""서버 없이 수집만 한 번 실행 (cron, GitHub Actions용).

    export SERPAPI_KEY=...
    python run_collect.py
"""
import sys

from collector import service, store

if __name__ == "__main__":
    conn = store.connect()
    result = service.collect_all(conn)
    conn.close()
    print(result)
    if result.get("searches") and result.get("error", 0) == result["searches"]:
        sys.exit("모든 검색이 실패했어요. SERPAPI_KEY와 남은 검색 횟수를 확인하세요.")
