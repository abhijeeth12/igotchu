FROM python:3.12.5-slim AS build
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .

FROM python:3.12.5-slim
WORKDIR /app
COPY --from=build /usr/local /usr/local
COPY app ./app
RUN useradd --uid 10001 app
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0"]
