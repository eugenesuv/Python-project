FROM python:3.11-slim

WORKDIR /app

# Установка системных зависимостей для Playwright
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    wget \
    gnupg \
    ca-certificates \
    fonts-liberation \
    fonts-unifont \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libnssutil3 \
    libsmime3 \
    libwayland-client0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    xdg-utils \
    libu2f-udev \
    libvulkan1 \
    libgobject-2.0-0 \
    libglib2.0-0 \
    libgio-2.0-0 \
    libexpat1 \
    libxcb1 \
    libx11-6 \
    libxext6 \
    libpango-1.0-0 \
    libcairo2 \
    && rm -rf /var/lib/apt/lists/*

# Копирование requirements и установка зависимостей
COPY requirements.txt .
# Увеличиваем таймаут и добавляем retry для pip
RUN pip install --upgrade pip && \
    pip install --no-cache-dir --default-timeout=100 --retries=5 -r requirements.txt

# Установка браузеров Playwright (без install-deps, т.к. зависимости уже установлены)
RUN playwright install chromium

# Копирование кода приложения
COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

