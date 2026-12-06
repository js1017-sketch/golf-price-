"""운영 서버(gunicorn)용 진입점: gunicorn -w 1 --threads 8 wsgi:app"""
from app import app, start_scheduler
from collector import store

store.connect().close()  # 테이블 생성
start_scheduler()
