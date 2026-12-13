FROM python:3.12-slim
WORKDIR /app
COPY bot/ ./bot/
COPY backend/app/ ./app/
COPY bot/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
CMD ["python", "-m", "bot.main"]
