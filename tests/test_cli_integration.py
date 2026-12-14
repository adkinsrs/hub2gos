"""Integration tests for hub2gos CLI (cli.py)."""

import json
import pytest
import traceback
from pathlib import Path

# Import your CLI's entry point directly
from hub2gos.cli import main

DATA_DIR = Path(__file__).parent / "data"
DATA_URL = "https://raw.githubusercontent.com/adkinsrs/hub2gos/refs/heads/main/tests/data"  # Not currently used.

ONE_FILE_HUB = str(DATA_DIR / "oneFileMode" / "hub.txt")
NORMAL_HUB = str(DATA_DIR / "normalMode" / "hub.txt")


@pytest.fixture
def run_cli(monkeypatch, capsys):
    """
    Fixture that returns a helper function to invoke the CLI in-process.
    This allows pytest-cov to track execution while mimicking the subprocess API.
    """
    def _run_cli(*args):
        # Mock sys.argv as if invoked from the command line
        monkeypatch.setattr("sys.argv", ["hub2gos.cli", *args])

        try:
            # Execute the CLI logic inside the same process
            main()
            captured = capsys.readouterr()
            # Return a mock object mimicking subprocess.CompletedProcess
            return type('MockResult', (), {'returncode': 0, 'stdout': captured.out, 'stderr': captured.err})

        except SystemExit as e:
            # argparse calls sys.exit() on errors and --help. We must catch it
            # so the test runner doesn't crash.
            captured = capsys.readouterr()

            if isinstance(e.code, int):
                code = e.code
            elif e.code is None:
                code = 0
            else:
                code = 1

            return type('MockResult', (), {'returncode': code, 'stdout': captured.out, 'stderr': captured.err})

        except Exception:
            # Catch standard Python runtime errors (FileNotFoundError, ValueError, etc.)
            # Print the traceback so capsys catches it, then simulate a crash exit code.
            traceback.print_exc()
            captured = capsys.readouterr()
            return type('MockResult', (), {'returncode': 1, 'stdout': captured.out, 'stderr': captured.err})
    return _run_cli


# ---------------------------------------------------------------------------
# One-file mode
# ---------------------------------------------------------------------------

class TestCliOneFileMode:
    def test_runs_without_error(self, run_cli):
        result = run_cli(ONE_FILE_HUB)
        assert result.returncode == 0, result.stderr

    def test_outputs_valid_json(self, run_cli):
        result = run_cli(ONE_FILE_HUB)
        assert result.returncode == 0, result.stderr
        spec = json.loads(result.stdout)
        assert isinstance(spec, dict)

    def test_output_has_views_or_tracks(self, run_cli):
        result = run_cli(ONE_FILE_HUB)
        spec = json.loads(result.stdout)
        assert "views" in spec or "tracks" in spec
        if "views" in spec:
            assert len(spec["views"]) > 0
        if "tracks" in spec:
            assert len(spec["tracks"]) > 0

    def test_output_file_flag_short(self, run_cli, tmp_path):
        out_file = tmp_path / "out.json"
        result = run_cli(ONE_FILE_HUB, "-o", str(out_file))
        assert result.returncode == 0, result.stderr
        assert out_file.exists()
        spec = json.loads(out_file.read_text())
        assert isinstance(spec, dict)

    def test_output_file_flag_long(self, run_cli, tmp_path):
        out_file = tmp_path / "out.json"
        result = run_cli(ONE_FILE_HUB, "--output", str(out_file))
        assert result.returncode == 0, result.stderr
        assert out_file.exists()


# ---------------------------------------------------------------------------
# Normal mode
# ---------------------------------------------------------------------------

class TestCliNormalMode:
    def test_missing_assembly_failure(self, run_cli):
        result = run_cli(NORMAL_HUB)
        assert result.returncode != 0
        assert "assembly genome must be passed" in result.stderr.lower()

    def test_runs_without_error(self, run_cli):
        result = run_cli(NORMAL_HUB, "-a", "mm10")
        assert result.returncode == 0, result.stderr

    def test_outputs_valid_json(self, run_cli):
        result = run_cli(NORMAL_HUB, "-a", "mm10")
        assert result.returncode == 0, result.stderr
        spec = json.loads(result.stdout)
        assert isinstance(spec, dict)

    def test_output_has_views_or_tracks(self, run_cli):
        result = run_cli(NORMAL_HUB, "-a", "mm10")
        spec = json.loads(result.stdout)
        assert "views" in spec or "tracks" in spec
        if "views" in spec:
            assert len(spec["views"]) > 0
        if "tracks" in spec:
            assert len(spec["tracks"]) > 0

    def test_output_file_flag_short(self, run_cli, tmp_path):
        out_file = tmp_path / "out.json"
        result = run_cli(NORMAL_HUB, "-a", "mm10", "-o", str(out_file))
        assert result.returncode == 0, result.stderr
        assert out_file.exists()
        spec = json.loads(out_file.read_text())
        assert isinstance(spec, dict)

    def test_coords_flag_short(self, run_cli):
        result = run_cli(NORMAL_HUB, "-a", "mm10", "-c", "chr1:1000000-2000000")
        assert result.returncode == 0, result.stderr

    def test_coords_flag_long(self, run_cli):
        result = run_cli(NORMAL_HUB, "-a", "mm10", "--coords", "chr1:1000000-2000000")
        assert result.returncode == 0, result.stderr

    def test_coords_output_is_valid_json(self, run_cli):
        result = run_cli(NORMAL_HUB, "-a", "mm10", "-c", "chr1:1000000-2000000")
        spec = json.loads(result.stdout)
        assert isinstance(spec, dict)


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

class TestCliEdgeCases:
    def test_missing_hub_file_exits_nonzero(self, run_cli):
        result = run_cli("/nonexistent/trackDb.txt")
        assert result.returncode != 0

    def test_missing_hub_file_reports_error(self, run_cli):
        result = run_cli("/nonexistent/trackDb.txt")
        assert result.stderr != ""

    def test_help_flag(self, run_cli):
        result = run_cli("--help")
        assert result.returncode == 0
        assert "trackhub" in result.stdout.lower()

    @pytest.mark.parametrize("flags, expected", [((), False), (("--allow-private-urls",), True)])
    def test_allow_private_urls_reaches_load_hub(self, run_cli, monkeypatch, flags, expected):
        import hub2gos.cli
        seen = {}
        real_load_hub = hub2gos.cli.load_hub

        def recording_load_hub(*args, **kwargs):
            seen.update(kwargs)
            return real_load_hub(*args, **kwargs)

        monkeypatch.setattr(hub2gos.cli, "load_hub", recording_load_hub)
        result = run_cli(ONE_FILE_HUB, *flags)
        assert result.returncode == 0, result.stderr
        assert seen["allow_private_urls"] is expected

    def test_no_args_exits_zero(self, run_cli):
        result = run_cli()
        assert result.returncode == 0

    def test_stdout_is_empty_when_output_file_given(self, run_cli, tmp_path):
        out_file = tmp_path / "out.json"
        result = run_cli(ONE_FILE_HUB, "-o", str(out_file))
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == ""

# ---------------------------------------------------------------------------
# Rendering options
# ---------------------------------------------------------------------------

def _track_dicts(spec):
    """Every dict in the spec that has a "data" entry (i.e. every data track)."""
    found = []
    def walk(node):
        if isinstance(node, dict):
            if "data" in node:
                found.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
    walk(spec)
    return found


class TestCliOptions:
    def test_default_x_axis_is_none(self, run_cli):
        result = run_cli(ONE_FILE_HUB)
        assert result.returncode == 0, result.stderr
        assert all(t["x"]["axis"] == "none" for t in _track_dicts(json.loads(result.stdout)))

    def test_x_axis_flag(self, run_cli):
        result = run_cli(ONE_FILE_HUB, "--x-axis", "top")
        assert result.returncode == 0, result.stderr
        assert all(t["x"]["axis"] == "top" for t in _track_dicts(json.loads(result.stdout)))

    def test_invalid_x_axis_rejected(self, run_cli):
        result = run_cli(ONE_FILE_HUB, "--x-axis", "left")
        assert result.returncode != 0

    def test_colorblind_flag(self, run_cli):
        result = run_cli(ONE_FILE_HUB, "--colorblind")
        assert result.returncode == 0, result.stderr
        hic = [t for t in _track_dicts(json.loads(result.stdout)) if t["data"]["type"] == "matrix"]
        assert hic and all(t["color"]["range"] == "cividis" for t in hic)

    def test_strict_urls_flag_fails_on_bad_url(self, run_cli, tmp_path):
        hub = tmp_path / "hub.txt"
        hub.write_text(
            "hub test\nshortLabel t\nlongLabel t\nuseOneFile on\nemail a@b.c\ngenome mm10\n\n"
            "track bed1\ntype bigBed\nbigDataUrl https://example.com/a.bb\n"
            "shortLabel b\nlongLabel b\nvisibility dense\n"
        )
        assert run_cli(str(hub)).returncode == 0
        result = run_cli(str(hub), "--strict-urls")
        assert result.returncode != 0
        assert "bed1" in result.stderr
