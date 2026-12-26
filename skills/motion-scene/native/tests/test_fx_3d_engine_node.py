"""Runs the browser engine's own test file from pytest, so the Python gate sees it.

The .mjs suite holds the check that the browser and Python cores agree. No
pytest run reached it before, so a failure there was invisible to every gate.
"""
import os, shutil, subprocess, sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT_S = float(os.environ.get("NOUGEN_NODE_TEST_TIMEOUT_S", "120"))

def test_fx_3d_engine_js_suite():
    node = shutil.which("node")
    if not node: pytest.skip("node is not on PATH")
    run = subprocess.run([node, "--test", os.path.join(HERE, "test_fx_3d_engine.mjs")],
                         capture_output=True, text=True, encoding="utf-8", errors="replace",
                         env={**os.environ, "NOUGEN_PYTHON": sys.executable}, timeout=TIMEOUT_S)
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-2000:]
    assert "# skipped 0" in run.stdout or "skipped 0" in run.stdout, run.stdout[-1500:]
