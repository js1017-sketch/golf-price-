FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn
COPY . .
ENV DB_PATH=/data/golf.db PORT=8000
VOLUME /data
EXPOSE 8000
# 워커 1개 + 스레드: 정기 수집 스케줄러가 한 번만 돌도록
CMD ["sh", "-c", "python -c 'from collector import store; store.connect().close()' && gunicorn -w 1 --threads 8 -b 0.0.0.0:$PORT 'wsgi:app'"]
