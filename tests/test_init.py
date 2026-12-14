"""Names a caller can import from the hub2gos package itself."""

import hub2gos
from hub2gos import build, exceptions, options, parser


def test_public_functions_are_importable_from_the_package():
    assert hub2gos.load_hub is parser.load_hub
    assert hub2gos.fetch_trackdb_path is parser.fetch_trackdb_path
    assert hub2gos.parse_hub_from_file is parser.parse_hub_from_file
    assert hub2gos.parse_tracks_from_trackdb is parser.parse_tracks_from_trackdb
    assert hub2gos.validate_hub_contents is parser.validate_hub_contents
    assert hub2gos.validate_track_contents is parser.validate_track_contents
    assert hub2gos.build_tracks is build.build_tracks
    assert hub2gos.compile_track_stanzas is build.compile_track_stanzas
    assert hub2gos.zoom_view_to_domain is build.zoom_view_to_domain


def test_options_and_exceptions_are_importable_from_the_package():
    assert hub2gos.RenderOptions is options.RenderOptions
    assert hub2gos.BuildResult is options.BuildResult
    assert hub2gos.SkippedTrack is options.SkippedTrack
    assert hub2gos.Hub2GosError is exceptions.Hub2GosError
    assert hub2gos.HubValidationError is exceptions.HubValidationError
    assert hub2gos.TrackUrlError is exceptions.TrackUrlError
