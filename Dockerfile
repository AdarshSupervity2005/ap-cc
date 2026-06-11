# Stage 1: Build with dependencies
FROM python:3.11-slim as builder

WORKDIR /opt/venv

# Install build essentials required for some python packages (e.g., pymupdf, thefuzz)
# This keeps the final image smaller.
RUN apt-get update && apt-get install -y build-essential && apt-get clean

COPY packages/requirements.txt packages/requirements.txt
RUN python -m venv .
# Note: It's good practice to upgrade pip inside the venv
RUN . bin/activate && pip install --upgrade pip && pip install --no-cache-dir -r packages/requirements.txt

# Stage 2: Final production image
FROM python:3.11-slim

# Set environment variables to prevent Python from writing .pyc files
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Default environment variables (can be overridden in Kubernetes)
ENV APP_ENV=production

# Database Configuration
# Default to SQLite for local development, override with PostgreSQL in K8s
ENV DATABASE_URL=sqlite:///./ap_data.db

# Google GenAI Configuration
ENV GEMINI_API_KEY=""
ENV GEMINI_MODEL_NAME=gemini-2.5-flash

# Document Storage Configuration
ENV PDF_STORAGE_PATH=sample_data/invoices
ENV GENERATED_PDF_STORAGE_PATH=generated_documents

# CORS Configuration - supports multiple origins separated by commas
# Default for local development, override in K8s with frontend service URL
ENV CORS_ORIGINS=http://localhost:3000

# Frontend URL for any backend-initiated requests (optional)
ENV FRONTEND_URL=http://localhost:3000

# Processing Configuration
ENV PARALLEL_WORKERS=9
ENV PRICE_TOLERANCE_PERCENT=5.0
ENV QUANTITY_TOLERANCE_PERCENT=0.0

WORKDIR /app

# Install curl for health checks
RUN apt-get update && apt-get install -y curl && apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy the virtual environment from the builder stage
COPY --from=builder /opt/venv /opt/venv

# Copy all necessary application code
COPY src ./src
COPY scripts ./scripts
COPY gunicorn ./gunicorn
COPY packages/requirements.txt packages/requirements.txt
COPY run.py .
COPY run_fresh.py .
COPY make_ingest.py .

# Copy sample data (was mounted as volume in docker-compose)
COPY sample_data ./sample_data

# Create necessary directories and set proper permissions
# These directories need to be writable for file uploads and database operations
RUN mkdir -p generated_documents && \
    mkdir -p sample_data/invoices && \
    mkdir -p /app/data && \
    chmod 755 generated_documents && \
    chmod 755 sample_data/invoices && \
    chmod 755 /app/data

# Add the venv to the PATH
ENV PATH="/opt/venv/bin:$PATH"

# Create entrypoint script for Docker compatibility
RUN printf '#!/bin/bash\n\
set -e\n\
\n\
echo "🚀 Starting Supervity AP Backend..."\n\
\n\
# Ensure all required directories exist with proper permissions\n\
echo "📁 Creating required directories..."\n\
mkdir -p "$PDF_STORAGE_PATH" "$GENERATED_PDF_STORAGE_PATH"\n\
chmod 755 "$PDF_STORAGE_PATH" "$GENERATED_PDF_STORAGE_PATH" 2>/dev/null || true\n\
\n\
# For SQLite databases, ensure the directory exists\n\
if [[ "$DATABASE_URL" == sqlite* ]]; then\n\
  db_path=$(echo "$DATABASE_URL" | sed "s|sqlite:///||")\n\
  db_dir=$(dirname "$db_path")\n\
  if [[ "$db_dir" != "." && "$db_dir" != "" ]]; then\n\
    echo "📁 Creating SQLite database directory: $db_dir"\n\
    mkdir -p "$db_dir"\n\
    chmod 755 "$db_dir" 2>/dev/null || true\n\
  fi\n\
fi\n\
\n\
echo "✅ Directory initialization complete"\n\
\n\
# Start the application\n\
echo "🚀 Starting Python application..."\n\
exec python "$@"\n\
' > /entrypoint.sh && chmod +x /entrypoint.sh

# Expose the port the app runs on
EXPOSE 8000

# Health check using /api/health endpoint
HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=40s \
  CMD curl -f http://localhost:8000/api/health || exit 1

# Set PYTHONPATH to include src directory
ENV PYTHONPATH="/app/src"

# The command to run the application.
ENTRYPOINT ["gunicorn", "-c", "gunicorn/dev.py"]