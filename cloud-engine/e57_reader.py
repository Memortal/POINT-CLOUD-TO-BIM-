"""Bounded-memory E57 preview extraction using libE57Format bindings.
Reads one scan at a time; refuses oversized scans before allocating arrays.
"""
import os, json
from pathlib import Path
import numpy as np
import pye57

def convert():
    root = Path(os.environ.get("SCAN_DATA_DIR", "/data/scans"))
    out = Path(os.environ.get("SCAN_PREVIEW_DIR", "/data/previews"))
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    limit = int(os.environ.get("SCAN_MAX_POINTS", "10000000"))
    for source in sorted(root.glob("*.e57")):
        e = pye57.E57(str(source))
        for i in range(e.scan_count):
            h = e.get_header(i)
            entry = {"source":source.stem,"scan":i,"points":int(h.point_count)}
            manifest.append(entry)
            if h.point_count > limit:
                entry["status"] = "requires chunked native reader"
                continue
            d = e.read_scan(i, ignore_missing_fields=True)
            xyz = np.column_stack([d[k] for k in ("cartesianX","cartesianY","cartesianZ")])
            xyz = xyz[np.isfinite(xyz).all(axis=1)]
            if not len(xyz):
                entry["status"] = "empty"
                continue
            origin = xyz.min(axis=0)
            cells = np.floor((xyz-origin)/0.05).astype(np.int64)
            _, indices = np.unique(cells, axis=0, return_index=True)
            xyz = xyz[indices]
            name = f"{source.stem}_{i}.bin"
            (xyz-origin).astype("<f4").tofile(out/name)
            entry.update(status="ready",file=name,origin=origin.tolist(),preview_points=len(xyz))
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
if __name__ == "__main__":
    convert()
