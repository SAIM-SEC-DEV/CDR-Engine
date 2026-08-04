# FORGE CDR Engine - Docker Image
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    # ClamAV client libraries
    libclamav-dev \
    # qpdf for PDF reconstruction
    qpdf \
    # LibreOffice for Office document reconstruction  
    libreoffice-headless \
    libreoffice-common \
    # File magic library
    libmagic1 \
    # PostgreSQL client libraries
    libpq-dev \
    gcc \
    # Cleanup
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create safe files directory
RUN mkdir -p /safe && chmod 755 /safe

# Default command (can be overridden in docker-compose)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
