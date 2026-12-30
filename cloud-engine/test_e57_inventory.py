"""Metadata fixtures only. No reconstruction benchmark."""
import unittest
from unittest.mock import MagicMock
from io import BytesIO
from e57_inventory import HEADER, inspect, remote


def fixture(start=1014):
    xml = b"""<e57Root xmlns="urn:test"><data3D><vectorChild><guid>a</guid>
    <pose><translation><x>2.5</x></translation></pose>
    <points recordCount="12000000"><prototype><rowIndex/><columnIndex/>
    <cartesianX type="Float"/></prototype></points></vectorChild></data3D>
    <images2D><vectorChild><associatedData3DGuid>a</associatedData3DGuid>
    <sphericalRepresentation/></vectorChild></images2D></e57Root>"""
    out = bytearray(3072)
    HEADER.pack_into(out, 0, b"ASTM-E57", 1, 0, len(out), start, len(xml), 1024)
    for byte in xml:
        if start % 1024 == 1020:
            out[start:start+4] = b"XXXX"
            start += 4
        out[start] = byte
        start += 1
    return out


class Inventory(unittest.TestCase):
    def test_offsets(self):
        for offset in (48, 1014, 1019, 1024, 2012):
            src = fixture(offset)
            r = inspect(lambda i, n: src[i:i+n], len(src))
            self.assertEqual(r["declared_records"], 12000000)
            self.assertTrue(r["scans"][0]["has_grid_indices"])
            self.assertEqual(r["scans"][0]["pose/translation"]["x"], "2.5")
            self.assertEqual(r["images"][0]["associated_scan"], "a")

    def test_truncation(self):
        src = fixture()
        with self.assertRaises(ValueError):
            inspect(lambda i, n: src[i:i+n], len(src)-1)
        with self.assertRaises(IOError):
            inspect(lambda i, n: src[i:i+48], len(src))

    def test_drive(self):
        src = fixture()
        for status, version, error in [(200, "1", True), (206, "2", True), (206, "1", False)]:
            session = MagicMock()
            meta, end = MagicMock(), MagicMock()
            meta.json.return_value = dict(size=len(src), version="1", sha256Checksum="test")
            end.json.return_value = dict(version=version)
            def response(n):
                ctx = MagicMock()
                res = ctx.__enter__.return_value
                res.status_code = status
                res.headers = {"Content-Range": f"bytes 0-{n-1}/{len(src)}"}
                res.raw = BytesIO(src)
                return ctx
            session.get.side_effect = [meta, response(48), response(2048), end]
            if error:
                with self.assertRaises(IOError):
                    remote(session, "file", "test")
            else:
                self.assertEqual(remote(session, "file", "test")["scan_count"], 1)
