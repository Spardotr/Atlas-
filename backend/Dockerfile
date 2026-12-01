FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# docker-compose builds with INSTALL_DEV=true to run pytest; Railway uses the default.
ARG INSTALL_DEV=false
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements.txt \
    && if [ "$INSTALL_DEV" = "true" ]; then pip install -r requirements-dev.txt; fi

COPY . .
RUN useradd --create-home --uid 10001 atlas && chmod +x entrypoint.sh
USER atlas

EXPOSE 8000
# CMD, not ENTRYPOINT: the worker service replaces it with its own start command.
CMD ["./entrypoint.sh"]
