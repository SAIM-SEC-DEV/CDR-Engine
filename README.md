# FORGE CDR Engine - Phase 3

Enterprise Content Disarm & Reconstruction (CDR) Engine with asynchronous file scanning, malware detection, and file sanitization using FastAPI, Celery, Redis, PostgreSQL, ClamAV, qpdf, and LibreOffice.

## Overview

FORGE is an enterprise-grade CDR engine that:
- Accepts file uploads via REST API
- Creates job records in PostgreSQL for tracking
- Processes files asynchronously using Celery workers
- Detects file MIME types using python-magic
- Scans files for malware using ClamAV
- **Reconstructs/sanitizes malicious files** using qpdf (PDFs) and LibreOffice (Office documents)
- Rescans reconstructed files to confirm safety
- Provides detailed job status including reconstruction results

## Architecture

```
┌─────────────┐     ┌──────────┐     ┌───────────┐
│   Client    │────▶│ FastAPI  │────▶│ PostgreSQL│
└─────────────┘     └──────────┘     └───────────┘
                         │
                         ▼
                    ┌──────────┐
                    │  Redis   │
                    └──────────┘
                         │
                         ▼
                    ┌──────────┐     ┌───────────┐
                    │  Celery  │────▶│  ClamAV   │
                    │  Worker  │     └───────────┘
                    └──────────┘
                         │
                         ▼ (if malicious)
              ┌──────────────────────┐
              │   Reconstructors     │
              │  ┌────────────────┐  │
              │  │ PDFReconstructor│ │──▶ qpdf
              │  ├────────────────┤  │
              │  │OfficeReconstructor││──▶ LibreOffice
              │  └────────────────┘  │
              └──────────────────────┘
                         │
                         ▼
                    ┌───────────┐
                    │ /safe/    │
                    │ directory │
                    └───────────┘
```

## Prerequisites

### System Requirements

- Python 3.10+
- Redis server
- PostgreSQL database
- ClamAV daemon
- **qpdf** (for PDF reconstruction)
- **LibreOffice** (for Office document reconstruction)

### Install System Dependencies

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install clamav clamav-daemon qpdf libreoffice libmagic1
sudo systemctl start clamav-daemon
sudo freshclam  # Update virus definitions
```

**macOS (Homebrew):**
```bash
brew install clamav qpdf libreoffice libmagic
```

**CentOS/RHEL:**
```bash
sudo yum install clamav clamd clamav-update qpdf libreoffice-core file-libs
sudo systemctl start clamd@scan
sudo freshclam
```

### Using Docker Compose (Recommended)

Start all required services (PostgreSQL, Redis, ClamAV, API, Worker):

```bash
docker-compose up -d
```

This will start:
- PostgreSQL on port 5432
- Redis on port 6379
- ClamAV on port 3310
- FORGE API on port 8000
- FORGE Celery Worker

## Installation

1. **Install Python dependencies:**

```bash
pip install -r requirements.txt
```

2. **Configure environment variables:**

```bash
cp .env.example .env
# Edit .env with your configuration
```

3. **Run database migrations:**

```bash
alembic upgrade head
```

## Running the Application

### 1. Start the FastAPI Server

```bash
# Development mode
python main.py

# Or with uvicorn directly
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Start the Celery Worker

In a separate terminal:

```bash
celery -A app.celery_app worker --loglevel=info
```

### 3. (Optional) Start Celery Beat for scheduled tasks

```bash
celery -A app.celery_app beat --loglevel=info
```

## API Endpoints

### Health Check
```http
GET /health
```

Returns the health status of the service.

**Response:**
```json
{
  "status": "healthy",
  "service": "FORGE CDR Engine",
  "version": "3.0.0"
}
```

### Upload File for Scanning
```http
POST /upload
Content-Type: multipart/form-data
```

Uploads a file for asynchronous virus scanning and potential reconstruction. Returns a job ID for tracking.

**Example using curl:**
```bash
curl -X POST "http://localhost:8000/upload" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@/path/to/your/file.pdf"
```

**Response (HTTP 202 Accepted):**
```json
{
  "job_id": 1,
  "status": "PENDING"
}
```

### Get Job Status
```http
GET /status/{job_id}
```

Retrieves the status and results of a file scanning job, including reconstruction details if applicable.

**Example:**
```bash
curl -X GET "http://localhost:8000/status/1"
```

**Response (Clean File):**
```json
{
  "job_id": 1,
  "filename": "document.pdf",
  "status": "COMPLETED",
  "mime_type": "application/pdf",
  "is_malicious": false,
  "signatures": [],
  "safe": true,
  "reconstruction_applied": false,
  "created_at": "2024-01-15T10:30:00Z",
  "completed_at": "2024-01-15T10:30:05Z"
}
```

**Response (Malicious File - Reconstructed):**
```json
{
  "job_id": 2,
  "filename": "infected.docx",
  "status": "COMPLETED",
  "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "is_malicious": true,
  "signatures": ["Win32.Macro.MalGen"],
  "safe": false,
  "reconstruction_applied": true,
  "reconstructed_file_path": "/safe/sanitized_infected.docx",
  "reconstruction_changes": [
    "Converting to DOCX format (macros stripped)",
    "Converted using LibreOffice headless mode",
    "Stripped all macros and VBA code",
    "Removed embedded ActiveX controls",
    "Sanitized embedded objects",
    "Preserved document formatting and editability"
  ],
  "post_reconstruction_scan": true,
  "created_at": "2024-01-15T10:35:00Z",
  "completed_at": "2024-01-15T10:35:15Z"
}
```

**Response (Job Pending):**
```json
{
  "job_id": 1,
  "filename": "document.pdf",
  "status": "PENDING",
  "mime_type": null,
  "is_malicious": null,
  "signatures": null,
  "safe": null,
  "reconstruction_applied": null,
  "created_at": "2024-01-15T10:30:00Z",
  "completed_at": null
}
```

## Supported File Types for Reconstruction

| MIME Type | Extension | Reconstructor | Output Format |
|-----------|-----------|---------------|---------------|
| `application/pdf` | .pdf | PDFReconstructor | PDF (linearized) |
| `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | .docx | OfficeReconstructor | DOCX |
| `application/msword` | .doc | OfficeReconstructor | DOCX |
| `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | .xlsx | OfficeReconstructor | PDF |
| `application/vnd.ms-excel` | .xls | OfficeReconstructor | PDF |
| `application/vnd.openxmlformats-officedocument.presentationml.presentation` | .pptx | OfficeReconstructor | PDF |
| `application/vnd.ms-powerpoint` | .ppt | OfficeReconstructor | PDF |
| `application/vnd.oasis.opendocument.text` | .odt | OfficeReconstructor | DOCX |
| `application/vnd.oasis.opendocument.spreadsheet` | .ods | OfficeReconstructor | PDF |
| `application/vnd.oasis.opendocument.presentation` | .odp | OfficeReconstructor | PDF |

## Reconstruction Process

When a file is detected as malicious:

1. **Detection**: ClamAV identifies malware signatures
2. **Reconstructor Selection**: Based on MIME type, appropriate reconstructor is selected
3. **Reconstruction**: 
   - **PDF**: Uses `qpdf --linearize --object-streams=disable` to rebuild the PDF structure
   - **Office**: Uses LibreOffice headless conversion to strip macros and embedded threats
4. **Verification**: Reconstructed file is rescanned to confirm safety
5. **Storage**: Safe file is saved to `/safe/` directory
6. **Reporting**: Job record updated with reconstruction details

## Configuration

| Environment Variable | Default | Description |
|---------------------|---------|-------------|
| `APP_NAME` | FORGE CDR Engine | Application name |
| `APP_VERSION` | 3.0.0 | Application version |
| `DEBUG` | false | Enable debug mode |
| `CLAMD_UNIX_SOCKET` | /var/run/clamav/clamd.ctl | Path to ClamAV Unix socket |
| `CLAMD_TCP_HOST` | localhost | ClamAV TCP host (fallback) |
| `CLAMD_TCP_PORT` | 3310 | ClamAV TCP port (fallback) |
| `MAX_FILE_SIZE` | 104857600 | Maximum file size in bytes (100MB) |
| `DATABASE_URL` | postgresql://forge:forge_password@localhost:5432/forge_cdr | PostgreSQL connection URL |
| `REDIS_URL` | redis://localhost:6379/0 | Redis connection URL |
| `CELERY_BROKER_URL` | redis://localhost:6379/0 | Celery broker URL |
| `CELERY_RESULT_BACKEND` | redis://localhost:6379/0 | Celery result backend URL |

## Error Handling

The API handles the following error cases:

- **400 Bad Request**: No file provided or empty file
- **404 Not Found**: Job ID does not exist
- **413 Payload Too Large**: File exceeds maximum size limit
- **500 Internal Server Error**: Unexpected processing errors
- **503 Service Unavailable**: ClamAV or other services unavailable

## Database Migrations

### Create a new migration:
```bash
alembic revision --autogenerate -m "Description of changes"
```

### Apply migrations:
```bash
alembic upgrade head
```

### Rollback one migration:
```bash
alembic downgrade -1
```

### View migration history:
```bash
alembic history
```

## Project Structure

```
/workspace
├── app/
│   ├── __init__.py              # Package exports
│   ├── main.py                  # FastAPI application
│   ├── config.py                # Configuration settings
│   ├── database.py              # Database session management
│   ├── models.py                # SQLAlchemy models
│   ├── schemas.py               # Pydantic schemas
│   ├── celery_app.py            # Celery application
│   ├── tasks.py                 # Celery tasks (scan + reconstruct)
│   └── reconstructors/          # File reconstruction module
│       ├── __init__.py
│       ├── base.py              # Abstract Reconstructor class
│       ├── pdf.py               # PDFReconstructor (qpdf)
│       └── office.py            # OfficeReconstructor (LibreOffice)
├── migrations/
│   ├── env.py                   # Alembic environment
│   └── versions/                # Migration scripts
│       ├── 001_initial_migration.py
│       └── 002_add_reconstruction_columns.py
├── alembic.ini                  # Alembic configuration
├── docker-compose.yml           # Docker services configuration
├── Dockerfile                   # Docker image definition
├── main.py                      # Entry point
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
└── README.md                    # This file
```

## Testing

### Test the upload flow:

```bash
# 1. Upload a file
JOB_RESPONSE=$(curl -s -X POST "http://localhost:8000/upload" \
  -F "file=@test_file.pdf")

# 2. Extract job_id
JOB_ID=$(echo $JOB_RESPONSE | jq -r '.job_id')

# 3. Poll for status until complete
while true; do
  STATUS=$(curl -s "http://localhost:8000/status/$JOB_ID" | jq -r '.status')
  echo "Status: $STATUS"
  if [ "$STATUS" = "COMPLETED" ] || [ "$STATUS" = "FAILED" ]; then
    break
  fi
  sleep 1
done

# 4. Get final result with reconstruction details
curl -s "http://localhost:8000/status/$JOB_ID" | jq
```

### Test with EICAR test file (harmless test virus):

```bash
# Create EICAR test file
echo 'X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!' > eicar.txt

# Upload for scanning
curl -X POST "http://localhost:8000/upload" \
  -F "file=@eicar.txt"
```

## Docker Deployment

### Build and run with Docker Compose:

```bash
# Build images
docker-compose build

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f api
docker-compose logs -f worker

# Run migrations
docker-compose exec api alembic upgrade head

# Stop all services
docker-compose down
```

## License

Enterprise Software - All Rights Reserved
