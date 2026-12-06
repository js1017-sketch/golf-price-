"""서버 없이 수집만 한 번 실행 (cron용).

    export NAVER_CLIENT_ID=...  NAVER_CLIENT_SECRET=...
    python run_collect.py
"""
from collector import service, store

if __name__ == "__main__":
    conn = store.connect()
    print(service.collect_all(conn))
    conn.close()
