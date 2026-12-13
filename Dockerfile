FROM python:3.12-slim-bookworm
ENV PATH="/usr/games:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends fortune-mod fortunes-min cowsay \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 wisecow \
    && useradd --uid 10001 --gid 10001 --no-create-home wisecow
WORKDIR /app
COPY app/server.py /app/server.py
USER 10001:10001
EXPOSE 4499 8443
ENTRYPOINT ["python", "/app/server.py"]
CMD ["--port", "4499"]
