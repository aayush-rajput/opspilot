FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt requirements-extra.txt ./
RUN pip install -r requirements.txt && pip install "psycopg[binary]"
COPY . .
RUN chmod +x docker/entrypoint.sh && useradd -m app && chown -R app /srv
USER app
EXPOSE 8000
ENTRYPOINT ["docker/entrypoint.sh"]
