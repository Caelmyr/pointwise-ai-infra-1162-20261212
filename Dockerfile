FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY . .
CMD ["python3", "-m", "selvagemill", "--db", "/shop/bench.sqlite", "serve", "--host", "0.0.0.0"]
