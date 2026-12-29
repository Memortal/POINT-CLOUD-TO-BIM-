"""Private preview API. Put behind authenticated HTTPS; do not expose publicly."""
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
root = Path(os.environ.get("SCAN_PREVIEW_DIR", "/data/previews"))
root.mkdir(parents=True,exist_ok=True)
app = FastAPI()
app.mount("/previews",StaticFiles(directory=root),name="previews")
@app.get("/health")
def health():
    return {"status":"ok","manifest_ready":(root/"manifest.json").exists()}

from fastapi.responses import FileResponse
@app.get('/')
def viewer():
    return FileResponse(Path(__file__).with_name('viewer.html'))
