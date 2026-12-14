"""The modules renamed in 0.6.0 still import under their old names, with a DeprecationWarning."""

import importlib
import os
import subprocess
import sys

import pytest

RENAMED = [
    ("components", "tracks", "VcfSpec"),
    ("containers", "views", "HiCViewSpec"),
    ("factory", "track_factory", "TrackSpecFactory"),
    ("compiler", "build", "build_tracks"),
]


@pytest.mark.parametrize("old, new, name", RENAMED)
def test_old_module_warns_and_re_exports(old, new, name):
    # Forget any earlier import, so the module runs again and warns.
    sys.modules.pop(f"hub2gos.{old}", None)
    with pytest.warns(DeprecationWarning, match=f"import from hub2gos.{new} instead"):
        old_module = importlib.import_module(f"hub2gos.{old}")
    new_module = importlib.import_module(f"hub2gos.{new}")
    assert getattr(old_module, name) is getattr(new_module, name)


def test_package_does_not_import_the_old_modules():
    # A fresh interpreter, so modules this test session already imported don't hide a warning.
    # Only hub2gos's own deprecation messages (which start with "hub2gos.") become errors.
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    result = subprocess.run(
        [sys.executable, "-W", "error:hub2gos.:DeprecationWarning", "-c", "import hub2gos, hub2gos.cli"],
        capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, result.stderr
