FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libxerces-c-dev && rm -rf /var/lib/apt/lists/*
COPY requirements.txt preview-requirements.txt ./
RUN pip install --no-cache-dir -r preview-requirements.txt
COPY drive_ingestion.py e57_reader.py serve.py viewer.html ./
ENV SCAN_DATA_DIR=/data/scans SCAN_PREVIEW_DIR=/data/previews
EXPOSE 8000
CMD ["uvicorn","serve:app","--host","0.0.0.0","--port","8000"]
