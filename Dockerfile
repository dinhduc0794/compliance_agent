FROM python:3.11-slim

# Cài ODBC Driver 17 for SQL Server (bắt buộc cho pyodbc + MS SQL)
RUN apt-get update && apt-get install -y \
    curl \
    gnupg \
    unixodbc-dev \
    && curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add - \
    && curl https://packages.microsoft.com/config/debian/11/prod.list \
       > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql17 \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Thư mục lưu vector DB (sẽ được mount qua volume)
RUN mkdir -p rag/chroma_db rag/data

EXPOSE 8000 8001 8002 8003 8004
