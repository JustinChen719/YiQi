FROM node:20-alpine AS web-builder

WORKDIR /app

RUN apk add --no-cache python3

COPY web/package.json web/package-lock.json ./web/
RUN npm --prefix ./web ci

COPY scripts ./scripts
COPY core/schemas/interface ./core/schemas/interface
COPY web ./web

RUN npm --prefix ./web run build


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY core ./core
COPY docker ./docker
COPY --from=web-builder /app/web/dist ./web/dist

RUN mkdir -p /app/workspace

EXPOSE 17170

CMD ["python", "-m", "docker.start"]
