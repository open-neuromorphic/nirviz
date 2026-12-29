import subprocess
import sys
from pathlib import Path

import numpy as np
import nir
import pytest

import nirviz

ROOT = Path(__file__).resolve().parent.parent


def _graph():
    a = np.ones(2)
    return nir.NIRGraph(
        nodes={
            "input": nir.Input(input_type=np.array([2])),
            "affine": nir.Affine(weight=np.zeros((2, 2)), bias=np.zeros(2)),
            "lif": nir.LIF(tau=a, r=a, v_leak=a, v_threshold=a),
            "output": nir.Output(output_type=np.array([2])),
        },
        edges=[("input", "affine"), ("affine", "lif"), ("lif", "output")],
    )


def _style(tmp_path, meta_line):
    text = (nirviz.visualize.default_style_file()).read_text()
    first, rest = text.split("\n", 1)[0], text.split("\n", 2)[2]
    assert first == "meta-categories:"
    path = tmp_path / "style.yml"
    path.write_text(f"meta-categories:\n{meta_line}\n{rest}")
    return path


def test_default_style_file_works_without_orientation_argument():
    viz = nirviz.visualize(_graph())
    assert viz.viz_graph.graph_attr["rankdir"] == "LR"
    assert "<svg" in str(viz)


def test_style_file_orientation_is_used(tmp_path):
    viz = nirviz.visualize(_graph(), style_file=_style(tmp_path, '  orientation: "vertical"'))
    assert viz.viz_graph.graph_attr["rankdir"] == "TB"


@pytest.mark.parametrize("legacy, rankdir", [("top-bottom", "TB"), ("left-right", "LR")])
def test_legacy_draw_direction_key_still_works(tmp_path, legacy, rankdir):
    viz = nirviz.visualize(_graph(), style_file=_style(tmp_path, f'  draw-direction: "{legacy}"'))
    assert viz.viz_graph.graph_attr["rankdir"] == rankdir


def test_argument_overrides_style_file(tmp_path):
    viz = nirviz.visualize(_graph(), style_file=_style(tmp_path, '  orientation: "vertical"'), orientation="horizontal")
    assert viz.viz_graph.graph_attr["rankdir"] == "LR"


def test_invalid_orientation_reports_source(tmp_path):
    with pytest.raises(ValueError, match="meta-categories/orientation"):
        nirviz.visualize(_graph(), style_file=_style(tmp_path, '  orientation: "diagonal"'))


def test_cli_respects_style_file_orientation(tmp_path):
    nir_path = tmp_path / "g.nir"
    nir.write(nir_path, _graph())
    style = _style(tmp_path, '  orientation: "vertical"')
    out = subprocess.run(
        [sys.executable, "-m", "nirviz", str(nir_path), "--yaml", str(style)],
        capture_output=True, text=True, check=True, cwd=ROOT,
    ).stdout
    # graphviz writes rankdir=TB layouts top-to-bottom: the SVG is taller than wide
    width = float(out.split('width="')[1].split("pt")[0])
    height = float(out.split('height="')[1].split("pt")[0])
    assert height > width
