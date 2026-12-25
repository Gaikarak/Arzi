FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ARZI_DB=/data/arzi.db
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --no-create-home arzi
COPY . .
EXPOSE 7860
CMD ["sh", "start.sh"]
