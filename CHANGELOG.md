# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.8.0] - 2026-12-14

### Removed

- **Breaking:** the deprecated module names `hub2gos.components`, `hub2gos.containers`, `hub2gos.factory` and `hub2gos.compiler`, renamed in 0.6.0, are gone. Import from `hub2gos.tracks`, `hub2gos.views`, `hub2gos.track_factory` and `hub2gos.build` instead, or from the `hub2gos` package itself. Imports from the package are unchanged.

## [0.7.1] - 2026-12-14

### Deprecated

- The old module names (`hub2gos.components`, `hub2gos.containers`, `hub2gos.factory` and `hub2gos.compiler`) will be removed in 0.8.0, and their `DeprecationWarning` now says so. The 0.6.0 notes had planned this for 0.7.0.

## [0.7.0] - 2026-12-14

### Added

- `allow_private_urls` keyword argument on `load_hub()` and `parse_tracks_from_trackdb()`, and the CLI's `--allow-private-urls` flag, to fetch hubs on private or local addresses on purpose (for example a local development server).
- `validate_track_contents` takes `check_extensions`, a list of track types whose data file must end with an ending Gosling can read (each type's `URL_EXTENSIONS`, such as `.bw` or `.bigwig` for bigWig). It checks `gos_url` if set, otherwise `bigDataUrl`, and raises `HubValidationError` naming the track and the accepted endings. An optional `file_names` mapping checks a file name instead of the URL, for files not uploaded yet. The default checks nothing. This lets an application reject at upload a track that `build_tracks` would otherwise skip with reason `url_check`.

### Changed

- **Breaking:** hub2gos no longer reads the `ENVIRONMENT` environment variable. `ENVIRONMENT=development` used to turn off the public-address check on remote URLs; pass `allow_private_urls=True` to `load_hub()` or `parse_tracks_from_trackdb()` instead, or `--allow-private-urls` on the command line. Library code now takes this as an argument, like every other setting.

### Security

- `load_hub` now fetches remote hub.txt, genomes.txt and trackDb files with a timeout (`FETCH_TIMEOUT`, 10 seconds), and refuses any URL that isn't http(s) or doesn't resolve to a public address, raising `HubValidationError`. This applies to the hub URL, a `genomesFile` or `trackDb` on another host, and every redirect, which is now followed one step at a time (at most `MAX_REDIRECTS`, 5) so each address is checked before it is requested. Before, these fetches had no timeout and no address check, so a hub URL from a user could reach internal hosts.
- Resolving a track's `bigDataUrl` to its final URL (`parse_tracks_from_trackdb`, and so `load_hub` in standard mode) now follows redirects the same way, one at a time with each address checked first and at most `MAX_REDIRECTS`. Before, `requests` followed them itself and the address was checked only afterwards, so a public `bigDataUrl` that redirected to a private address made the server contact it. Any problem still keeps the URL as written.

## [0.6.0] - 2026-12-14

### Added

- `fetch_trackdb_path`, `parse_hub_from_file`, `parse_tracks_from_trackdb`, `validate_hub_contents`, `validate_track_contents` and `zoom_view_to_domain` can be imported from the `hub2gos` package itself, like `load_hub` and `build_tracks`, so callers don't need to know which module each one lives in.

### Changed

- Modules renamed to say what they hold: `hub2gos.components` is now `hub2gos.tracks`, `hub2gos.containers` is now `hub2gos.views`, `hub2gos.factory` is now `hub2gos.track_factory`, and `hub2gos.compiler` is now `hub2gos.build`. Imports from the `hub2gos` package itself are unchanged. The test files are renamed to match.

### Deprecated

- The old module names (`hub2gos.components`, `hub2gos.containers`, `hub2gos.factory` and `hub2gos.compiler`) still import, re-exporting the new modules, but emit a `DeprecationWarning`. They will be removed in a later minor release.

## [0.5.0] - 2026-12-13

### Removed

- **Breaking:** `ViewSpecFactory` and `VIEW_TYPE_MAP` are removed from `hub2gos.factory`. `build_tracks()` never used them: it picks the view template (`MultiWigSpec` or `HiCViewSpec`) itself, and the factory's views differed from the ones `build_tracks()` draws. Build views with `build_tracks()`, or create a `ViewSpec` subclass directly.

### Changed

- A multiWig view's title is now its container's `shortLabel`, as in the UCSC Genome Browser, falling back to the container's `track` name when it has no `shortLabel`. It was always the `track` name. The view's id (`{prefix}view-{track}`) is unchanged.

## [0.4.1] - 2026-12-13

### Fixed

- The API reference now lists the module constants (`HIC_COLORSCALES`, the `SKIP_*` reason codes, `COLORBLIND_PALETTE`, the `HIC_HIGHLIGHT_*` settings, and the others), which Sphinx had left out.

## [0.4.0] - 2026-12-13

### Added

- A user guide on the documentation site (`docs/source/user_guide.md`) covering the Python workflow: loading hubs, `build_tracks` and `compile_track_stanzas`, every `RenderOptions` field, skipped-track reason codes, palette order, track type policy, Hi-C views, track ids, and the `gos_*` hub fields. The API reference now includes `hub2gos.options` and `hub2gos.exceptions`.
- `HiCViewSpec` container: a square overlay view holding one Hi-C track, with id `{prefix}view-{track}`, so callers can overlay their own tracks (such as a highlighted region) on the matrix.
- `RenderOptions(hic_highlight=(chromosome, start, end))` draws a translucent yellow box over that region on every Hi-C matrix (for example, around the gene being viewed). `HiCViewSpec` takes the same region as `highlight`. The box is a track with id `{prefix}highlight-{track}`; its look is set by `HIC_HIGHLIGHT_COLOR`, `HIC_HIGHLIGHT_OPACITY` and `HIC_HIGHLIGHT_STROKE_WIDTH`.
- `HiCSpec` takes a `colorscale` argument (one of `HIC_COLORSCALES`; default "bupu").
- `build_tracks(stanzas, options)` returns a `BuildResult`: the rendered tracks in hub order, a `SkippedTrack` entry for each track that couldn't be drawn, and `hic_found`. Each entry has the track name, label, type, parent (for multiWig members), a message for the hub's author, and a reason code (`url_check`, `refused_type`, `unsupported_type` or `empty_container`). Tracks hidden with `visibility hide` are not reported. Use it to build your own layout; `compile_track_stanzas` is now `build_tracks` followed by `gos.vertical`.
- `RenderOptions` dataclass holding the rendering options below. Pass it as `options=` to `build_tracks` or `compile_track_stanzas`.
- `RenderOptions.x_axis` ("none", "top" or "bottom"), and the CLI's matching `--x-axis` flag.
- Layout options in `RenderOptions`: `width`, `height`, `prefix` (prepended to every track and view id, so one hub can be drawn twice in a spec), `hic_colorscale`, and `visibility_scale` (how each visibility scales the track height; default dense 1.0, full 1.5). `TrackSpec` and `ViewSpec` take matching `width` and `height` arguments, and `TrackSpec` takes `visibility_scale`.
- `RenderOptions.scale_multiwig_height` applies `visibility_scale` to multiWig views too (off by default, so they keep the base height), and `RenderOptions.default_visibility` sets the visibility of a stanza with no `visibility` field (default "dense", as before).
- Track type policy: `RenderOptions.builders` swaps in your own `TrackSpec` subclass for a track type (or adds a type), and `RenderOptions.refuse` leaves a type out with a reason, reported as `refused_type`. For example, `RenderOptions(refuse={"bam": "BAM tracks are too resource-intensive."})`.
- Colorblind mode: `RenderOptions(colorblind=True)` (or `--colorblind`) replaces the hub's track colors with colorcet's `glasbey_cool` palette (`COLORBLIND_PALETTE`, the same one gEAR uses), in hub order, and draws Hi-C tracks with the "cividis" color scale. A caller can pass its own `palette` instead; it repeats if there are more tracks than colors. Colors follow hub order: every track of a supported, non-refused type except Hi-C takes the next color, even when it is hidden or fails the URL check, so two panels drawn from the same hub get the same colors.
- URL checks: each track's data URL must be an absolute http(s) URL and, for BigWig, BED, BAM and VCF tracks, end with the expected suffix (query strings are allowed). By default (`url_check="skip"`) a failing track is logged and left out; with `RenderOptions(url_check="error")` or `--strict-urls` it raises `TrackUrlError` (a `ValueError` subclass).
- All `gos_*` stanza fields reach the track spec as `gos_options`. BigInteract tracks read `gos_flip` to draw arcs downward.
- `build_tracks`, `compile_track_stanzas`, `load_hub`, `RenderOptions`, `BuildResult`, `SkippedTrack` and the exceptions can be imported from `hub2gos` directly.
- `validate_track_contents(stanzas, allowed_types=...)` accepts only the given track types (default: all supported types), so an application can reject a type, such as BAM, when a hub is uploaded.
- `hub2gos.exceptions` module with `Hub2GosError` and `HubValidationError`. `HubValidationError` is also a `ValueError`, so existing `except ValueError` code keeps working.

### Changed

- **Breaking:** the default x-axis is now "none" on every track (was "top"). Use `x_axis="top"` or `--x-axis top` for the old look.
- **Breaking:** `validate_hub_contents` and `validate_track_contents` now return `None` and raise `HubValidationError` with a message for the hub's author, instead of logging and returning `False`.
- BigInteract arcs use the track color as a stroke with width 1, and the data source reads the chromosome (column 0) as well as the strand. Ported from gEAR.
- Hi-C tracks are wrapped in a `HiCViewSpec`, so their top-level id is `view-{track}` (the track inside keeps `track-{track}`) and the title moves to the view.
- `render()` checks the data URL before encoding; `get_encoding()` still builds the encoding without checks. MultiWig views leave out members whose URL fails, and are skipped if none are left.
- Skipped tracks (unsupported type, hidden, failed URL check, empty MultiWig container) are logged with the track name and reason.
- A stanza with no `track` field raises `HubValidationError` (still a `ValueError`).
- New runtime dependency: `colorcet>=3.1.0` (no dependencies of its own), for the colorblind palette.
- `quick_viewer.html` loads gosling.js 1.0.7 (was 1.0.6), the same version gEAR uses.

### Fixed

- VCF tracks were a copy of the BigWig encoding and used fields the Gosling VCF data source doesn't have ("start", "end", "value"). They are now drawn as points at each variant's "POS", with a tooltip showing the position, REF, ALT and mutation type.
- `fetch_trackdb_path` reads whole genomes.txt stanzas: `trackDb` no longer has to be the line right after `genome`, and an assembly name only matches exactly (asking for "mm1" no longer matches "mm10"). Ported from gEAR.

## [0.3.0]

### Added

- Print help in CLI call if no arguments provided.
- parser.py can read hub files, and corresponding genomes and tracksDb references from a relative or a remote (http/https) location

### Changed

- Moved some loading functionality from cli.py into `load_hub` function in parser.py.

## [0.2.1]

### Changed

- Moved assembly check earlier for a fail-fast approach.

### Fixes

- Fixing test_cli_integration.py pytest fixture where assembly is not passed for a UCSC standard trackhub.

## [0.2.0]

### Notes

- Currently the trackhub parsing works only for local files. The code from where this package originated actually parses remote copies of files, so I plan to make this work for local and remote trackhub files soon.

### Added

- Added pytest CI/CD Github Action with an accompanying badge in the README
- Assembly CLI argument (-a) to specify assembly for a standard UCSC trackhub file. This is important because the genomes.txt file can reference trackDb files for multiple assemblies. This argument is not needed for the useOneFile mode, as only one assembly is allowed for that

### Changed

- Changing default track height from 25 to 50px
- Added "axis=top" to the x-axis property for each track.
- HiC tracks will use the "width" value for width and height.  This helps with keeping the aspect ratio square.

### Fixed

- Fixing bug with width not being set properly for non-multiwig track files
- Uploading from a standard UCSC normal Trackhub file works now.

## [0.1.1] - 2026-07-03

### Added

- A CHANGELOG.md

### Changed

- Changing minimum python version from 3.10 to 3.11 as the end-of-life for 3.10 is in October 2026
- Adjusting some things in the pyproject.toml

## [0.1.0] - 2026-07-03

### Added

- Core implementation of the Track Hub parsing engine.
- Data models for various Gosling tracks.
  - BAM
  - BigBed
  - BigInteract
  - BigWig
  - HiC
  - VCF
- Container management for `MultiWigSpec` overlay View.
- Central `TrackSpecFactory` for dynamic track initialization.
- Central `ViewSpecFactory` for dynamic view initialization
- Command-line interface via `hub2gos.cli`.
- Comprehensive test suite covering compiler and factory modules. All tests passed... for now.
