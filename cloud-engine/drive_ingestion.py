"""Download selected private Drive files to a remote worker using ADC."""
import os
from pathlib import Path
import json
import google.auth
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

def ingest():
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive.readonly"])
    drive = build("drive", "v3", credentials=credentials, cache_discovery=False)
    ids = json.loads(os.environ["SCAN_DRIVE_FILE_IDS"])
    root = Path(os.environ.get("SCAN_DATA_DIR", "/data/scans"))
    root.mkdir(parents=True, exist_ok=True)
    for i, file_id in enumerate(ids):
        meta = drive.files().get(fileId=file_id, fields="name,size", supportsAllDrives=True).execute()
        if not meta["name"].lower().endswith(".e57"):
            raise ValueError("Expected E57 input")
        target = root / f"scan_{i:02d}.e57"
        partial = target.with_suffix(".part")
        with partial.open("wb") as stream:
            downloader = MediaIoBaseDownload(stream, drive.files().get_media(fileId=file_id, supportsAllDrives=True), chunksize=16*1024*1024)
            done = False
            while not done:
                status, done = downloader.next_chunk(num_retries=5)
                if status:
                    print(f"Scan {i}: {status.progress():.1%}", flush=True)
        if partial.stat().st_size != int(meta["size"]):
            raise IOError("Download size mismatch")
        partial.replace(target)

if __name__ == "__main__":
    ingest()
