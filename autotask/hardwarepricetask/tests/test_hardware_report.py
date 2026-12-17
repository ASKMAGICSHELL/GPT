import base64
import gzip
import hashlib
import json
import re
import shutil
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
            manifest_path = output_dir / "manifest.json"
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

            # Every SVG geometry primitive must declare both paint attributes.
            svg_ns = "{http://www.w3.org/2000/svg}"
            for tag in ("rect", "line", "polyline", "circle"):
                for element in root.iter(svg_ns + tag):
                    self.assertIn("fill", element.attrib, f"{tag} is missing explicit fill")
                    self.assertIn("stroke", element.attrib, f"{tag} is missing explicit stroke")
            for element in root.iter(svg_ns + "text"):
                self.assertIn("fill", element.attrib, "text is missing explicit fill")
            background = root.find(svg_ns + "rect")
            self.assertIsNotNone(background)
            self.assertEqual(background.attrib.get("stroke"), "none")
            for element in root.iter(svg_ns + "line"):
                self.assertEqual(element.attrib.get("fill"), "none")

            # Preserve the approved two-column card geometry while improving readability.
            self.assertIn('height:720px;overflow-y:auto;overflow-x:hidden', html)
            svg_text = svg_bytes.decode("utf-8")
            self.assertIn('width="586" height="330"', svg_text)
            self.assertIn('font-size="20" font-weight="700" fill="#20242a"', svg_text)
            self.assertIn('font-size="14" text-anchor="end"', svg_text)
            self.assertIn('font-size="14" text-anchor="middle"', svg_text)
            self.assertIn('font-size="28" font-weight="700" fill="#171a1f"', svg_text)
            self.assertIn('font-size="15" fill="#5d6672"', svg_text)
            self.assertIn('<circle cx="158" cy="84"', svg_text)
            self.assertIn('<text x="171" y="89" font-size="13"', svg_text)
            self.assertEqual(root.attrib["width"], "1240")
            self.assertEqual(manifest["date_window"]["count"], 7)
            self.assertEqual(manifest["date_window"]["start"], "2026-12-11")
            self.assertEqual(manifest["date_window"]["end"], "2026-12-17")

            self.assertIn('new DecompressionStream("gzip")', html)
            self.assertIn('crypto.subtle.digest("SHA-256"', html)
            self.assertIn("new DOMParser()", html)
            self.assertNotIn("Chart.js", html)
            self.assertNotIn("recharts", html.lower())


    def test_default_output_uses_unique_temp_directory(self):
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run(
                [sys.executable, str(BUILDER), str(FIXTURE)],
                cwd=cwd, check=True, capture_output=True, text=True,
            )
            self.assertIn("Build successful", result.stdout)
            match = re.search(r"Output directory: (.+)", result.stdout)
            self.assertIsNotNone(match)
            output_dir = Path(match.group(1).strip())
            try:
                self.assertTrue(output_dir.is_absolute())
                self.assertNotEqual(output_dir, Path(cwd))
                self.assertTrue((output_dir / "hardware_charts_appblock.html").is_file())
                self.assertTrue((output_dir / "manifest.json").is_file())
                self.assertFalse((Path(cwd) / "output").exists())
            finally:
                shutil.rmtree(output_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()