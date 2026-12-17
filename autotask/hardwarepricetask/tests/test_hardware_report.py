import base64
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "hardware_report.py"
FIXTURE = ROOT / "tests" / "test_price_history.json"


class HardwareReportBuildTests(unittest.TestCase):
    def test_full_appblock_build_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "output"
            result = subprocess.run(
                [sys.executable, str(BUILDER), str(FIXTURE), "--output-dir", str(output_dir)],
                check=True, capture_output=True, text=True,
            )
            self.assertIn("Build successful", result.stdout)

            html_path = output_dir / "hardware_charts_appblock.html"
            manifest_path = Path(tmp) / "manifest.json"
            html = html_path.read_text(encoding="utf-8")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            match = re.search(r'const encoded = "([A-Za-z0-9+/=]+)";', html)
            self.assertIsNotNone(match)
            encoded = match.group(1)
            self.assertEqual(len(encoded), manifest["base64_characters"])

            svg_bytes = gzip.decompress(base64.b64decode(encoded, validate=True))
            self.assertEqual(len(svg_bytes), manifest["svg_bytes"])
            self.assertEqual(hashlib.sha256(svg_bytes).hexdigest(), manifest["svg_sha256"])

            root = ET.fromstring(svg_bytes)
            self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
            charts = root.findall(".//{http://www.w3.org/2000/svg}g")
            self.assertEqual(len(charts), 14)
            self.assertEqual(manifest["chart_count"], 14)

            self.assertIn('new DecompressionStream("gzip")', html)
            self.assertIn('crypto.subtle.digest("SHA-256"', html)
            self.assertIn("new DOMParser()", html)
            self.assertNotIn("Chart.js", html)
            self.assertNotIn("recharts", html.lower())


if __name__ == "__main__":
    unittest.main()
