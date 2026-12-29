import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import nir
import numpy as np
import pytest

import nirviz

ROOT = Path(__file__).resolve().parent.parent
SVG = "{http://www.w3.org/2000/svg}"

# Force a non UTF-8 default encoding, as on Windows before Python 3.15
LEGACY_ENCODING = {**os.environ, "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "ascii", "LC_ALL": "C"}


def _graph(name):
    return nir.NIRGraph(
        nodes={
            "input": nir.Input(input_type=np.array([2])),
            name: nir.Threshold(threshold=np.ones(2)),
            "output": nir.Output(output_type=np.array([2])),
        },
        edges=[("input", name), (name, "output")],
    )


def _titles(svg, kind):
    groups = ET.fromstring(svg).iter(f"{SVG}g")
    return sorted(g.find(f"{SVG}title").text for g in groups if g.get("class") == kind)


@pytest.mark.parametrize("name", ["block:0", "<x>", "<b>x</b>", "a&amp;b", "%3", "a\\", 'a\\"b'])
def test_special_characters_in_node_name(name):
    svg = str(nirviz.visualize(_graph(name), orientation="horizontal"))
    assert _titles(svg, "node") == sorted(["input", "output", name])
    assert _titles(svg, "edge") == sorted([f"input->{name}", f"{name}->output"])


def test_saved_svg_is_utf8(tmp_path):
    nir.write(tmp_path / "g.nir", _graph("\u03c4"))
    subprocess.run(
        [sys.executable, "-m", "nirviz", str(tmp_path / "g.nir"), str(tmp_path / "g.svg")],
        env=LEGACY_ENCODING, cwd=ROOT, check=True,
    )
    assert "\u03c4" in _titles((tmp_path / "g.svg").read_bytes(), "node")


def test_cli_stdout_is_utf8(tmp_path):
    nir.write(tmp_path / "g.nir", _graph("\u03c4"))
    out = subprocess.run(
        [sys.executable, "-m", "nirviz", str(tmp_path / "g.nir")],
        env=LEGACY_ENCODING, cwd=ROOT, check=True, stdout=subprocess.PIPE,
    ).stdout
    assert "\u03c4" in _titles(out, "node")


def test_import_does_not_write_to_stdout():
    # Same situation as a source checkout where nirviz is not installed
    code = "import sys, importlib.metadata as m\ndef missing(name): raise m.PackageNotFoundError(name)\nm.version = missing\nimport nirviz"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True, capture_output=True).stdout
    assert out == b""
