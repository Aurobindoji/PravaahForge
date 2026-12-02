"""Test settings: each program's data folder in a temporary place (set before the programs are imported)."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TMP = tempfile.mkdtemp(prefix="reborn_tests_")
os.environ.setdefault("REBORN_SEWER_HOME", os.path.join(_TMP, "sewer"))
os.environ.setdefault("REBORN_WATER_HOME", os.path.join(_TMP, "water"))
SAMPLE_KML = os.path.join(ROOT, "samples", "sample_area.kml")
