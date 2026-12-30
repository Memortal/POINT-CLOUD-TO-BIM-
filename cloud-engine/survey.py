"""Private streaming survey for pye57==0.6.0. No inferred architecture."""
from pathlib import Path
import json
import hashlib
import numpy as np
import pye57
from e57_inventory import local


def chunks(e, i, capacity=200000):
    h = e.get_header(i)
    offset = 0
    with e.open_scan_raw(i, ignore_unsupported_fields=True, points_per_chunk=capacity) as reader:
        for data in reader:
            if "cartesianX" in data:
                xyz = np.column_stack([data["cartesian"+a] for a in "XYZ"])
                invalid = data.get("cartesianInvalidState", 0)
            else:
                r, a, b = (data["spherical"+s] for s in ("Range", "Azimuth", "Elevation"))
                xy = r * np.cos(b)
                xyz = np.column_stack((xy*np.cos(a), xy*np.sin(a), r*np.sin(b)))
                invalid = data.get("sphericalInvalidState", 0)
            mask = (invalid == 0) & np.isfinite(xyz).all(axis=1)
            ids = offset + np.flatnonzero(mask)
            offset += len(mask)
            yield e.to_global(xyz[mask], h.rotation, h.translation), ids
    if offset != h.point_count:
        raise IOError("Decoded record count differs from header")


def survey(source, output, budget=250000, capacity=200000):
    with open(source, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    root = Path(output) / digest
    root.mkdir(parents=True, exist_ok=True)
    report = local(source)
    report.update(sha256=digest, sample_budget=budget)
    total = max(1, report["declared_records"])
    with pye57.E57(str(source)) as e:
        for rec in report["scans"]:
            i = rec["index"]
            path = root / f"survey-v1-{budget}-{i}.npz"
            if not path.exists():
                rng = np.random.default_rng(i)
                target = budget * rec["records"] // total
                lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
                n = 0
                points, ids, keys = np.empty((0,3)), np.empty(0, np.int64), np.empty(0)
                if rec["records"]:
                    for p, idx in chunks(e, i, capacity):
                        if len(p) == 0:
                            continue
                        lo, hi = np.minimum(lo,p.min(0)), np.maximum(hi,p.max(0))
                        n += len(p)
                        # Keep the smallest uniform keys across all chunks.
                        k = rng.random(len(p))
                        if target == 0:
                            continue
                        take = k < keys.max() if len(keys) == target else slice(None)
                        keys = np.concatenate((keys, k[take]))
                        points = np.concatenate((points, p[take]))
                        ids = np.concatenate((ids, idx[take]))
                        if len(keys) > target:
                            keep = np.argpartition(keys, target)[:target]
                            keys, points, ids = keys[keep], points[keep], ids[keep]
                tmp = path.with_suffix(".part")
                with tmp.open("wb") as f:
                    np.savez(f, xyz=points, record=ids, valid=n, bounds=[lo,hi])
                tmp.replace(path)
            with np.load(path) as cached:
                valid = int(cached["valid"])
                rec.update(valid=valid, invalid_or_nonfinite=rec["records"]-valid,
                           world_bounds=cached["bounds"].tolist() if valid else None,
                           sample_file=path.name, sampled=len(cached["record"]))
            print("Scan", i, "valid", valid, flush=True)
    (root / f"survey-{budget}.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    return report


if __name__ == "__main__":
    import sys
    survey(*sys.argv[1:])
