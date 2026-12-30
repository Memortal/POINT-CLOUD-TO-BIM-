"""Read only the ASTM E57 header and XML pages, locally or via Drive ADC.

Use python e57_inventory.py file.e57 or configure SCAN_DRIVE_FILE_IDS as
for drive_ingestion.py and omit paths. Redirect stdout to private storage.
Record counts include invalid points. No point packets or CRCs are validated.
"""
import json
import os
import struct
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

HEADER = struct.Struct("<8sIIQQQQ")


def inspect(read, size):
    """read(offset, length) must return exactly the requested physical bytes."""
    magic, major, minor, length, start, count, page = HEADER.unpack(read(0, HEADER.size))
    if magic != b"ASTM-E57" or major != 1 or length != size:
        raise ValueError("Unsupported or incomplete E57")
    if page != 1024 or size % page or not HEADER.size <= start < size:
        raise ValueError("Invalid page layout")
    if start % page >= page - 4 or not 0 < count <= 64 * 1024**2:
        raise ValueError("Invalid XML offset or XML exceeds memory policy")

    # Physical addresses include 4 checksum bytes per page. XML length excludes them.
    first, skip = divmod(start, page)
    pages = (skip + count + page - 5) // (page - 4)
    if (first + pages) * page > size:
        raise ValueError("Truncated XML")
    data = bytearray()
    for pos in range(first, first + pages, 4096):
        n = min(first + pages - pos, 4096) * page
        buf = read(pos * page, n)
        if len(buf) != n:
            raise IOError("Short read")
        for i in range(0, n, page):
            data.extend(buf[i + skip:i + page - 4])
            skip = 0
    del data[count:]
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(data)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    if root.tag != "e57Root":
        raise ValueError("Missing E57 root")

    def fields(node, names):
        return {name: {v.tag: v.text for v in node.findall(name + "/*")}
                for name in names if node.find(name) is not None}

    scans = []
    for index, scan in enumerate(root.findall("data3D/*")):
        points = scan.find("points")
        if points is None or points.find("prototype") is None:
            raise ValueError("Missing point definition")
        attrs = {v.tag: dict(v.attrib) for v in points.find("prototype")}
        records = int(points.attrib["recordCount"])
        if records < 0:
            raise ValueError("Negative record count")
        scans.append(dict(index=index, records=records, fields=attrs,
                          has_grid_indices={"rowIndex", "columnIndex"} <= attrs.keys(),
                          guid=scan.findtext("guid"),
                          **fields(scan, ["pose/translation", "pose/rotation",
                                          "cartesianBounds", "sphericalBounds", "indexBounds",
                                          "colorLimits", "intensityLimits"])))
    images = [dict(associated_scan=image.findtext("associatedData3DGuid"),
                   representations=[v.tag for v in image if v.tag.endswith("Representation")],
                   **fields(image, ["pose/translation", "pose/rotation"]))
              for image in root.findall("images2D/*")]
    return dict(version=[major, minor], bytes=size, xml_bytes=count,
                coordinate_metadata=root.findtext("coordinateMetadata"),
                scan_count=len(scans), declared_records=sum(s["records"] for s in scans),
                scans=scans, image_count=len(images), images=images,
                verification="Metadata only. Point validity, registration and CRC unchecked.")


def local(path):
    with Path(path).open("rb") as stream:
        def read(offset, length):
            stream.seek(offset)
            return stream.read(length)
        return inspect(read, os.fstat(stream.fileno()).st_size)


def remote(session, file_id, expected_sha=None):
    from urllib.parse import quote
    url = "https://www.googleapis.com/drive/v3/files/" + quote(file_id, safe="")
    params = dict(supportsAllDrives="true")
    meta = session.get(url, params=dict(params, fields="size,sha256Checksum,version"), timeout=45)
    meta.raise_for_status()
    info = meta.json()
    if expected_sha and info.get("sha256Checksum") != expected_sha:
        raise ValueError("Source revision differs from inventory")
    size = int(info["size"])

    def read(offset, length):
        span = f"{offset}-{offset + length - 1}"
        with session.get(url, params=dict(params, alt="media"), stream=True, timeout=90,
                         headers={"Range": "bytes=" + span, "Accept-Encoding": "identity"}) as res:
            res.raise_for_status()
            if res.status_code != 206 or res.headers.get("Content-Range") != f"bytes {span}/{size}":
                raise IOError("Range request not honored")
            result = res.raw.read(length)
            if len(result) != length:
                raise IOError("Incomplete range")
            return result

    report = inspect(read, size)
    after = session.get(url, params=dict(params, fields="version"), timeout=45)
    after.raise_for_status()
    if after.json()["version"] != info["version"]:
        raise IOError("Source changed during inventory")
    return dict(report, drive=info)


def authorized():
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive.readonly"])
    session = AuthorizedSession(credentials)
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
    return session


if __name__ == "__main__":
    if sys.argv[1:]:
        reports = [local(p) for p in sys.argv[1:]]
    else:
        with authorized() as client:
            reports = [remote(client, fid) for fid in json.loads(os.environ["SCAN_DRIVE_FILE_IDS"])]
    print(json.dumps(reports, indent=2))
