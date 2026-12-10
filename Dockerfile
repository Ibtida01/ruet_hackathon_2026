FROM python:3.13.5-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /service
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 nightwatch && mkdir /data && chown nightwatch:nightwatch /data
COPY app ./app
USER nightwatch
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s CMD python -c 'import os, urllib.request; urllib.request.urlopen("http://127.0.0.1:"+os.environ["PORT"]+"/health", timeout=2)'
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --timeout-keep-alive 10"]
