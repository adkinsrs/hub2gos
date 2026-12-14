# hub2gos: Claude Code Instructions

hub2gos is a Python library and CLI that turns a UCSC Track Hub (`hub.txt`, `genomes.txt`, `trackDb.txt`, or a single `useOneFile` hub) into a Gosling JSON spec. The output is a starting point that a person edits, not a finished layout. See `README.md` for supported track types and their limits.

## Code readability

A person reads this code and every change made to it. Keep code, comments, and documentation readable for a human first.

## Architecture

The pipeline runs in one direction:

1. `parser.py`: reads hub files (local or http/https), parses stanzas into dicts, validates them. `load_hub()` is the entry point that does I/O. The `parse_*` functions take file contents as strings.
2. `track_factory.py`: maps a stanza's `type` to a track spec class (`TRACK_TYPE_MAP`, `TrackSpecFactory`).
3. `tracks.py`: one `TrackSpec` subclass per track type. `get_encoding()` builds the `gos.Track`, and `render()` applies visibility and the URL check.
4. `views.py`: view templates that draw tracks as one view (`MultiWigSpec` as a `gos.overlay`, and `HiCViewSpec`, a square view around one Hi-C track). `build_tracks()` picks the template; there is no view factory.
5. `options.py`: `RenderOptions` (how to draw: sizes, id prefix, colors, URL check mode, and the track type policy `builders`/`refuse`), plus `BuildResult` and `SkippedTrack`, which `build_tracks()` returns.
6. `build.py`: `build_tracks()` turns the stanzas into tracks plus a report of skipped tracks with reason codes. `compile_track_stanzas()` wraps those in one `gos.vertical` view, with an optional zoom to coordinates.
7. `cli.py`: argparse wrapper around `load_hub` + `compile_track_stanzas`.

`utils.py` holds helpers used in more than one place, such as the position-string parser and the spec node search and replace.

`components.py`, `containers.py`, `factory.py` and `compiler.py` are the pre-0.6.0 names of `tracks.py`, `views.py`, `track_factory.py` and `build.py`. They only re-export the new module and warn. Don't add code to them, and don't import them from inside the package.

## Relationship to gEAR

The code started in gEAR (https://github.com/IGS/gEAR). The plan is for gEAR to import hub2gos instead of keeping its own copy. In gEAR the equivalent code lives in:

- `lib/gear/trackhub.py`: the parser and validation (plus gEAR-only upload processing).
- `www/api/resources/gosling_spec.py`: the track spec classes, `build_gosling_tracks`, and gEAR's page layout.

Boundary: hub2gos owns parsing, generic validation, and converting a stanza into a track. gEAR keeps its own layout (genome-wide and chromosome views, panels A and B, annotation tracks, HiGlass gene lookup), its site policy (allowed hub domains, the ban on VCF and Hi-C tracks for human assemblies), and file conversion or HiGlass ingestion. Don't pull gEAR-specific behavior into this package. Expose an option or extension point instead.

If a gEAR checkout exists locally (often a sibling directory `../gEAR`), it is read-only reference material. Don't edit it from this repository.

## Coding conventions

- Supported Python is 3.11 to 3.14 (the CI matrix). Don't use syntax newer than 3.11, such as PEP 695 `type` aliases or generic class syntax.
- Use the module `logger` (`logging.getLogger(__name__)`), never `print`, except for CLI output. The package installs a `NullHandler` in `__init__.py`, so library code must not configure logging.
- Library code shouldn't read environment variables or global config. Pass behavior in as arguments. The `ENVIRONMENT` check in `parser._is_safe_public_http_url` is a gEAR holdover that should become a parameter.
- Keep network I/O in the loading functions. Parsing and spec building take plain data and make no network calls.
- Every network request needs a timeout.
- Hub fields starting with `gos_` are hub2gos's own extension fields, such as `gos_url`. They pass through parsing untouched.
- The `gosling` Python package (`gos`) has loose type stubs, so `# pyright: ignore[...]` comments on encodings are expected. It validates the spec against the Gosling JSON schema when you call `to_json()`/`to_dict()`. Use that as a check.

## Public API

gEAR and other users import these: `load_hub`, `parse_hub_from_file`, `parse_tracks_from_trackdb`, `fetch_trackdb_path`, `validate_hub_contents`, `validate_track_contents`, `build_tracks`, `compile_track_stanzas`, `zoom_view_to_domain`, `RenderOptions`, `BuildResult`, `SkippedTrack`, the exceptions, `TrackSpecFactory`, and the spec and view classes.

- A caller's site policy (refusing a track type, its own encoding for a type) goes through `RenderOptions.refuse` and `RenderOptions.builders`, never through patching module globals such as `TRACK_TYPE_MAP`.
- A skipped track is reported in `BuildResult.skipped` with a reason code as well as logged. New skip reasons get a `SKIP_*` constant in `options.py`.

- A change to a public signature, return type, or raised exception is a breaking change. Record it in `CHANGELOG.md` and call it out in your summary.
- The package is pre-1.0, so a breaking change bumps the minor version.
- Before changing a public function, check how gEAR's copy is used (see the files above) so the change moves the two codebases closer together, not further apart.

## Testing

- From the repository root, run `pytest`. `pyproject.toml` already adds coverage options and puts `src` on the path.
- Run one file or test with `pytest tests/test_parser.py -k <name>`.
- Tests are named after their module: `tests/test_<module>.py`. Integration tests for the CLI are in `tests/test_cli_integration.py`. Hub fixtures are in `tests/data/normalMode` and `tests/data/oneFileMode`.
- Tests must not touch the network. Mock `requests.get` and `requests.head` (and `socket.getaddrinfo` for URL safety checks). The `*.live.txt` fixtures point at real URLs and are for manual checks only.
- For spec output, assert on the dict structure (`view.to_dict()`, or the parsed JSON): track ids, data `type`/`url`, encodings, and order. Don't compare raw JSON strings.
- Tests check that the spec is correct, not that the data streams. To check rendering, paste the spec into `quick_viewer.html` in a browser.

## Documentation

- When you add or change a track type, update the "Supported Formats & Compression Matrices" table in `README.md`.
- When you change CLI flags, update the "CLI Usage" block in `README.md` so it matches `--help`.
- When you add or change a `RenderOptions` field, a skip reason, a track id pattern, or a `gos_*` field, update `docs/source/user_guide.md`.
- Check the docs build without warnings: `sphinx-build -b html docs/source <output dir>`.
- Add entries under an `## [Unreleased]` heading in `CHANGELOG.md` (Keep a Changelog format).
- The API docs are built by Sphinx autodoc from docstrings (`docs/source`, deployed by `.github/workflows/docs.yml`). Keep docstrings accurate. They are the API reference.

## Releases

Versions are managed by bump-my-version (`[tool.bumpversion]` in `pyproject.toml`), which updates `pyproject.toml` and `src/hub2gos/__init__.py`, commits, and tags. Never bump the version, tag, push, or publish to PyPI or GHCR unless the user asks.

## Git and GitHub

- `main` is the only long-lived branch. Do work on a feature branch off `main`.
- Never post comments on GitHub issues or PRs, and never open PRs. Leave commit messages, PR descriptions, and issue comments for the user to write, unless they ask you to.
- Keep each diff to one change. Don't reformat files you didn't otherwise touch.

## Do not touch

- `dist/`, `.coverage`, `coverage.xml`, `.pytest_cache/`, `__pycache__/`: generated files.
- The `gh-pages` branch: the docs workflow builds it.
- `quick_viewer.html` loads a pinned `gosling.js` from esm.sh. Change the version only on purpose, and keep it in line with the version gEAR loads.

## Skills

Use the `hub2gos-guardrails` skill for bug fixes, GitHub issues, parser or validation changes, track encoding changes, public API changes, and any edit to `quick_viewer.html`.
