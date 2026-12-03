FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Copy dependency specifications and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy bot source code
COPY . /app/crous_bot

# Set working directory to project root so package imports work
WORKDIR /app

CMD ["python", "-m", "crous_bot.main"]
