"""Unit tests for hub2gos.compiler module."""

import pytest
import gosling as gos
from hub2gos.compiler import compile_track_stanzas, zoom_view_to_domain, COLORBLIND_PALETTE
from hub2gos.exceptions import TrackUrlError

@pytest.fixture
def mock_bigwig_stanza():
    return {
        "track": "test_signal",
        "type": "bigWig",
        "bigDataUrl": "https://example.com/test.bigWig",
        "shortLabel": "Test Signal",
        "longLabel": "Test Signal Track",
        "visibility": "dense"
    }

@pytest.fixture
def mock_multiwig_hierarchy():
    return [
        {
            "track": "multiwig_parent",
            "container": "multiWig",
            "shortLabel": "Overlay Group",
            "longLabel": "Overlay Container Group",
            "visibility": "dense"
        },
        {
            "track": "child_track_1",
            "parent": "multiwig_parent",
            "type": "bigWig",
            "bigDataUrl": "https://example.com/child1.bigWig",
            "shortLabel": "Child 1",
            "longLabel": "Child 1 Track",
            "visibility": "dense"
        }
    ]

class TestCompileTrackStanzas:
    def test_compile_empty_list_returns_empty_view(self):
        result = compile_track_stanzas([])
        assert isinstance(result, gos.View)
        assert isinstance(result.to_dict(), dict)

    def test_compile_single_track(self, mock_bigwig_stanza):
        result = compile_track_stanzas([mock_bigwig_stanza])
        assert isinstance(result, gos.View)
        result_dict = result.to_dict()
        assert "tracks" in result_dict or "views" in result_dict

    def test_compile_multiwig_container(self, mock_multiwig_hierarchy):
        result = compile_track_stanzas(mock_multiwig_hierarchy)
        assert isinstance(result, gos.View)
        serialized_str = str(result.to_dict())
        assert "multiwig_parent" in serialized_str

    def test_compile_with_coords_triggers_zoom(self, mock_bigwig_stanza):
        coords_str = "chr2:5000-10000"
        result = compile_track_stanzas([mock_bigwig_stanza], coords=coords_str)
        result_dict = result.to_dict()
        assert "xDomain" in result_dict
        assert result_dict["xDomain"]["chromosome"] == "chr2"

class TestZoomViewToDomain:
    @pytest.fixture
    def empty_base_view(self):
        return gos.vertical()

    def test_returns_view_object(self, empty_base_view):
        result = zoom_view_to_domain(empty_base_view, "chr1:1000-2000")
        assert isinstance(result, gos.View)

    def test_sets_x_domain_with_exact_chromosome(self, empty_base_view):
        result = zoom_view_to_domain(empty_base_view, "chr7:5000-6000")
        result_dict = result.to_dict()
        assert result_dict["xDomain"]["chromosome"] == "chr7"

    def test_x_domain_applies_base_padding(self, empty_base_view):
        BASE_PADDING = 1500
        start, end = 5000, 6000
        result = zoom_view_to_domain(empty_base_view, f"chr14:{start}-{end}")
        result_dict = result.to_dict()
        interval = result_dict["xDomain"]["interval"]
        assert interval[0] == start - BASE_PADDING
        assert interval[1] == end + BASE_PADDING


class TestCompileXAxis:
    def test_x_axis_reaches_tracks_and_multiwig_members(self, mock_bigwig_stanza, mock_multiwig_hierarchy):
        result = compile_track_stanzas([mock_bigwig_stanza, *mock_multiwig_hierarchy], x_axis="bottom")
        spec = str(result.to_dict())
        assert "'axis': 'bottom'" in spec
        assert "'axis': 'top'" not in spec and "'axis': 'none'" not in spec

    def test_default_x_axis_is_none(self, mock_bigwig_stanza):
        track = compile_track_stanzas([mock_bigwig_stanza]).to_dict()["views"][0]["tracks"][0]
        assert track["x"]["axis"] == "none"


def _stanza(track, track_type, url, **extra):
    stanza = {
        "track": track, "type": track_type, "bigDataUrl": url,
        "shortLabel": track, "longLabel": track, "visibility": "dense",
    }
    stanza.update(extra)
    return stanza


def _views(result):
    """Top-level entries of the compiled spec. gos.vertical wraps a bare track in a view; unwrap it."""
    entries = []
    for view in result.to_dict()["views"]:
        if "id" not in view and len(view.get("tracks", [])) == 1:
            view = view["tracks"][0]
        entries.append(view)
    return entries


class TestCompileUrlCheck:
    def test_bad_url_is_skipped_and_logged(self, caplog):
        stanzas = [
            _stanza("good", "bigWig", "https://example.com/1.bw"),
            _stanza("bad", "bigBed", "https://example.com/1.bb"),
        ]
        with caplog.at_level("WARNING", logger="hub2gos"):
            views = _views(compile_track_stanzas(stanzas))
        assert [v["id"] for v in views] == ["track-good"]
        assert "bad" in caplog.text

    def test_bad_url_raises_in_error_mode(self):
        stanzas = [_stanza("bad", "bigBed", "https://example.com/1.bb")]
        with pytest.raises(TrackUrlError, match="bad"):
            compile_track_stanzas(stanzas, url_check="error")

    def test_unsupported_type_is_logged(self, caplog):
        stanzas = [
            _stanza("good", "bigWig", "https://example.com/1.bw"),
            _stanza("odd", "bigChain", "https://example.com/1.bb"),
        ]
        with caplog.at_level("WARNING", logger="hub2gos"):
            views = _views(compile_track_stanzas(stanzas))
        assert [v["id"] for v in views] == ["track-good"]
        assert "odd" in caplog.text and "bigChain" in caplog.text


class TestCompileHiC:
    def test_hic_is_wrapped_in_a_square_view(self):
        stanzas = [
            _stanza("bw1", "bigWig", "https://example.com/1.bw"),
            _stanza("hic1", "hic", "https://higlass.example.com/api/v1/tileset_info/?d=hic"),
        ]
        views = _views(compile_track_stanzas(stanzas))
        assert [v["id"] for v in views] == ["track-bw1", "view-hic1"]
        assert views[1]["width"] == views[1]["height"]
        assert views[1]["tracks"][0]["id"] == "track-hic1"


@pytest.fixture
def mixed_stanzas():
    return [
        _stanza("bw1", "bigWig", "https://example.com/1.bw", color="rgb(255,0,0)"),
        _stanza("hic1", "hic", "https://higlass.example.com/api/v1/tileset_info/?d=hic"),
        {"track": "group", "container": "multiWig", "type": "bigWig",
         "shortLabel": "group", "longLabel": "group", "visibility": "dense"},
        _stanza("child1", "bigWig", "https://example.com/c1.bw", parent="group", color="rgb(0,255,0)"),
        _stanza("child2", "bigWig", "https://example.com/c2.bw", parent="group", color="rgb(0,0,255)"),
        _stanza("bi1", "bigInteract", "https://higlass.example.com/api/v1/tileset_info/?d=bi",
                gos_flip="true"),
    ]


class TestCompileColorsAndOrder:
    def test_tracks_keep_hub_order(self, mixed_stanzas):
        ids = [v["id"] for v in _views(compile_track_stanzas(mixed_stanzas))]
        assert ids == ["track-bw1", "view-hic1", "view-group", "track-bi1"]

    def test_hub_colors_kept_by_default(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas))
        assert views[0]["color"] == {"value": "rgb(255,0,0)"}
        assert [t["color"] for t in views[2]["tracks"]] == [{"value": "rgb(0,255,0)"}, {"value": "rgb(0,0,255)"}]

    def test_colorblind_replaces_colors_in_hub_order(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, colorblind=True))
        assert views[0]["color"] == {"value": COLORBLIND_PALETTE[0]}
        assert [t["color"] for t in views[2]["tracks"]] == [
            {"value": COLORBLIND_PALETTE[1]}, {"value": COLORBLIND_PALETTE[2]},
        ]
        assert views[3]["stroke"] == {"value": COLORBLIND_PALETTE[3]}

    def test_colorblind_uses_cividis_for_hic(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, colorblind=True))
        assert views[1]["tracks"][0]["color"]["range"] == "cividis"

    def test_custom_palette_wins(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, palette=["#111111", "#222222"]))
        assert views[0]["color"] == {"value": "#111111"}
        # The palette repeats when there are more tracks than colours.
        assert [t["color"]["value"] for t in views[2]["tracks"]] == ["#222222", "#111111"]

    def test_x_axis_option_reaches_every_track(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, x_axis="bottom"))
        assert views[0]["x"]["axis"] == "bottom"
        assert views[1]["tracks"][0]["x"]["axis"] == "bottom"
        assert all(t["x"]["axis"] == "bottom" for t in views[2]["tracks"])
        assert views[3]["x"]["axis"] == "bottom"

    def test_gos_fields_reach_the_track(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas))
        assert views[3]["y"]["flip"] is True

    def test_output_is_deterministic(self, mixed_stanzas):
        first = compile_track_stanzas(mixed_stanzas, colorblind=True).to_json()
        second = compile_track_stanzas(mixed_stanzas, colorblind=True).to_json()
        assert first == second
