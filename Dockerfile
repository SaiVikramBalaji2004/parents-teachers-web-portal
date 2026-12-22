FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "gunicorn>=23,<24" && useradd --create-home portal && mkdir /data && chown portal:portal /data
COPY portal.py pdf_engine.py wsgi.py index.html app.js style.css manifest.json sw.js icon.svg ./
COPY make_guide.py ./
RUN python make_guide.py
ENV PORTAL_DB=/data/portal.sqlite3 PORTAL_DEMO=0 PORTAL_SECURE_COOKIE=1
USER portal
EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn --preload --workers 1 --threads 4 --bind 0.0.0.0:${PORT:-8000} wsgi:application"]
