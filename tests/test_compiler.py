"""Unit tests for hub2gos.compiler module."""

import pytest
import gosling as gos
from hub2gos.compiler import build_tracks, compile_track_stanzas, zoom_view_to_domain, COLORBLIND_PALETTE
from hub2gos.options import RenderOptions, SkippedTrack
from hub2gos.components import BigWigSpec, HiCSpec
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
        result = compile_track_stanzas([mock_bigwig_stanza, *mock_multiwig_hierarchy], options=RenderOptions(x_axis="bottom"))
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
            compile_track_stanzas(stanzas, options=RenderOptions(url_check="error"))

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
        views = _views(compile_track_stanzas(mixed_stanzas, options=RenderOptions(colorblind=True)))
        assert views[0]["color"] == {"value": COLORBLIND_PALETTE[0]}
        assert [t["color"] for t in views[2]["tracks"]] == [
            {"value": COLORBLIND_PALETTE[1]}, {"value": COLORBLIND_PALETTE[2]},
        ]
        assert views[3]["stroke"] == {"value": COLORBLIND_PALETTE[3]}

    def test_colorblind_uses_cividis_for_hic(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, options=RenderOptions(colorblind=True)))
        assert views[1]["tracks"][0]["color"]["range"] == "cividis"

    def test_custom_palette_wins(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, options=RenderOptions(palette=["#111111", "#222222"])))
        assert views[0]["color"] == {"value": "#111111"}
        # The palette repeats when there are more tracks than colours.
        assert [t["color"]["value"] for t in views[2]["tracks"]] == ["#222222", "#111111"]

    def test_x_axis_option_reaches_every_track(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas, options=RenderOptions(x_axis="bottom")))
        assert views[0]["x"]["axis"] == "bottom"
        assert views[1]["tracks"][0]["x"]["axis"] == "bottom"
        assert all(t["x"]["axis"] == "bottom" for t in views[2]["tracks"])
        assert views[3]["x"]["axis"] == "bottom"

    def test_gos_fields_reach_the_track(self, mixed_stanzas):
        views = _views(compile_track_stanzas(mixed_stanzas))
        assert views[3]["y"]["flip"] is True

    def test_output_is_deterministic(self, mixed_stanzas):
        first = compile_track_stanzas(mixed_stanzas, options=RenderOptions(colorblind=True)).to_json()
        second = compile_track_stanzas(mixed_stanzas, options=RenderOptions(colorblind=True)).to_json()
        assert first == second


class TestRenderOptions:
    def test_defaults(self):
        options = RenderOptions()
        assert (options.x_axis, options.url_check, options.colorblind, options.palette) == ("none", "skip", False, None)

    @pytest.mark.parametrize("kwargs,match", [
        ({"x_axis": "left"}, "x_axis"),
        ({"url_check": "warn"}, "url_check"),
    ])
    def test_invalid_values_raise(self, kwargs, match):
        with pytest.raises(ValueError, match=match):
            RenderOptions(**kwargs)

    def test_palette_list_is_stored_as_tuple(self):
        assert RenderOptions(palette=["#111111"]).palette == ("#111111",)


class TestBuildTracksSkipReport:
    def test_returns_tracks_in_hub_order(self, mixed_stanzas):
        result = build_tracks(mixed_stanzas)
        ids = [t.to_dict()["id"] for t in result.tracks]
        assert ids == ["track-bw1", "view-hic1", "view-group", "track-bi1"]
        assert result.skipped == []

    def test_hic_found(self, mixed_stanzas):
        assert build_tracks(mixed_stanzas).hic_found is True
        assert build_tracks([s for s in mixed_stanzas if s["type"] != "hic"]).hic_found is False

    def test_hidden_hic_is_not_found(self):
        stanzas = [_stanza("hic1", "hic", "https://higlass.example.com/api/v1/tileset_info/?d=hic", visibility="hide")]
        assert build_tracks(stanzas).hic_found is False

    def test_bad_url_is_reported_with_reason_code(self):
        stanzas = [_stanza("bed1", "bigBed", "https://example.com/1.bb", shortLabel="Peaks")]
        result = build_tracks(stanzas)
        assert result.tracks == []
        (entry,) = result.skipped
        assert (entry.track, entry.label, entry.type, entry.reason, entry.parent) == (
            "bed1", "Peaks", "bigBed", "url_check", None)
        assert "bed1" in entry.message and ".bed.gz" in entry.message

    def test_unsupported_type_is_reported(self):
        result = build_tracks([_stanza("odd", "bigChain", "https://example.com/1.bb")])
        assert [(e.track, e.reason) for e in result.skipped] == [("odd", "unsupported_type")]

    def test_hidden_tracks_are_not_reported(self):
        stanzas = [
            _stanza("bw1", "bigWig", "https://example.com/1.bw", visibility="hide"),
            # A hidden track's URL is never used, so a bad one isn't reported either.
            _stanza("bed1", "bigBed", "https://example.com/1.bb", visibility="hide"),
            {"track": "group", "container": "multiWig", "type": "bigWig",
             "shortLabel": "group", "longLabel": "group", "visibility": "hide"},
        ]
        result = build_tracks(stanzas)
        assert result.tracks == [] and result.skipped == []

    def test_failed_multiwig_member_is_reported_with_parent(self, mixed_stanzas):
        mixed_stanzas[4]["bigDataUrl"] = "https://example.com/c2.txt"
        result = build_tracks(mixed_stanzas)
        assert [(e.track, e.reason, e.parent) for e in result.skipped] == [("child2", "url_check", "group")]
        group = next(t.to_dict() for t in result.tracks if t.to_dict().get("id") == "view-group")
        assert [t["id"] for t in group["tracks"]] == ["track-child1"]

    def test_first_remaining_multiwig_member_keeps_the_y_axis(self, mixed_stanzas):
        """gEAR's endpoint tests pin this (TestGoslingMultiWigSkippedMembers)."""
        mixed_stanzas[3]["bigDataUrl"] = "https://example.com/c1.txt"
        mixed_stanzas.insert(5, _stanza("child3", "bigWig", "https://example.com/c3.bw", parent="group"))
        result = build_tracks(mixed_stanzas)
        group = next(t.to_dict() for t in result.tracks if t.to_dict().get("id") == "view-group")
        assert [(t["id"], t["y"]["axis"]) for t in group["tracks"]] == [
            ("track-child2", "right"), ("track-child3", "none"),
        ]

    def test_rest_of_spec_renders_when_a_multiwig_is_dropped(self, mixed_stanzas):
        mixed_stanzas[3]["bigDataUrl"] = "https://example.com/c1.txt"
        mixed_stanzas[4]["bigDataUrl"] = "https://example.com/c2.txt"
        view = compile_track_stanzas(mixed_stanzas)
        gos.View.from_dict(view.to_dict())
        assert [v["id"] for v in _views(view)] == ["track-bw1", "view-hic1", "track-bi1"]

    def test_multiwig_with_no_drawable_members_is_dropped_and_reported(self, mixed_stanzas):
        mixed_stanzas[3]["bigDataUrl"] = "https://example.com/c1.txt"
        mixed_stanzas[4]["bigDataUrl"] = "https://example.com/c2.txt"
        result = build_tracks(mixed_stanzas)
        assert [(e.track, e.reason, e.parent) for e in result.skipped] == [
            ("child1", "url_check", "group"),
            ("child2", "url_check", "group"),
            ("group", "empty_container", None),
        ]
        assert "view-group" not in [t.to_dict()["id"] for t in result.tracks]

    def test_multiwig_with_no_members_is_reported(self):
        stanzas = [{"track": "group", "container": "multiWig", "type": "bigWig",
                    "shortLabel": "group", "longLabel": "group", "visibility": "dense"}]
        result = build_tracks(stanzas)
        assert [(e.track, e.reason) for e in result.skipped] == [("group", "empty_container")]
        assert "no bigWig tracks" in result.skipped[0].message

    def test_error_mode_raises_on_first_bad_url(self):
        stanzas = [
            _stanza("good", "bigWig", "https://example.com/1.bw"),
            _stanza("bad", "bigBed", "https://example.com/1.bb"),
        ]
        with pytest.raises(TrackUrlError, match="'bad' can't be drawn"):
            build_tracks(stanzas, RenderOptions(url_check="error"))

    def test_skipped_tracks_keep_their_palette_color_slot(self):
        stanzas = [
            _stanza("bad", "bigBed", "https://example.com/1.bb"),
            _stanza("good", "bigWig", "https://example.com/1.bw"),
        ]
        result = build_tracks(stanzas, RenderOptions(palette=["#111111", "#222222"]))
        assert result.tracks[0].to_dict()["color"] == {"value": "#222222"}

    def test_skipped_entry_to_dict(self):
        entry = SkippedTrack(track="t", label="T", type="bam", reason="url_check", message="m")
        assert entry.to_dict() == {"track": "t", "label": "T", "type": "bam", "reason": "url_check",
                                   "message": "m", "parent": None}


class TestTrackPolicy:
    def test_refused_type_is_reported_with_reason(self):
        stanzas = [
            _stanza("bam1", "bam", "https://example.com/1.bam", shortLabel="Reads"),
            _stanza("bw1", "bigWig", "https://example.com/1.bw"),
        ]
        result = build_tracks(stanzas, RenderOptions(refuse={"bam": "BAM tracks are too resource-intensive."}))
        assert [t.to_dict()["id"] for t in result.tracks] == ["track-bw1"]
        (entry,) = result.skipped
        assert (entry.track, entry.label, entry.type, entry.reason) == ("bam1", "Reads", "bam", "refused_type")
        assert entry.message == "Track 'bam1' (bam) was skipped: BAM tracks are too resource-intensive."

    def test_refused_multiwig_member_is_reported_with_parent(self, mixed_stanzas):
        result = build_tracks(mixed_stanzas, RenderOptions(refuse={"bigWig": "No signal tracks."}))
        assert [(e.track, e.reason, e.parent) for e in result.skipped] == [
            ("bw1", "refused_type", None),
            ("child1", "refused_type", "group"),
            ("child2", "refused_type", "group"),
            ("group", "empty_container", None),
        ]

    def test_refused_types_take_no_palette_color(self):
        stanzas = [
            _stanza("bam1", "bam", "https://example.com/1.bam"),
            _stanza("bw1", "bigWig", "https://example.com/1.bw"),
        ]
        result = build_tracks(stanzas, RenderOptions(palette=["#111111", "#222222"], refuse={"bam": "no"}))
        assert result.tracks[0].to_dict()["color"] == {"value": "#111111"}

    def test_builder_replaces_a_track_type(self):
        class TallBigWig(BigWigSpec):
            def get_encoding(self, width, height, prefix="", is_child=False):
                return super().get_encoding(width, 999, prefix, is_child)

        stanzas = [_stanza("bw1", "bigWig", "https://example.com/1.bw")]
        result = build_tracks(stanzas, RenderOptions(builders={"bigWig": TallBigWig}))
        assert result.tracks[0].to_dict()["height"] == 999

    def test_builder_can_add_a_track_type(self):
        stanzas = [_stanza("custom1", "bigWigLike", "https://example.com/1.bw")]
        assert build_tracks(stanzas).skipped[0].reason == "unsupported_type"
        result = build_tracks(stanzas, RenderOptions(builders={"bigWigLike": BigWigSpec}))
        assert result.skipped == []
        assert result.tracks[0].to_dict()["id"] == "track-custom1"

    def test_refuse_wins_over_builders(self):
        stanzas = [_stanza("bw1", "bigWig", "https://example.com/1.bw")]
        result = build_tracks(stanzas, RenderOptions(builders={"bigWig": BigWigSpec}, refuse={"bigWig": "no"}))
        assert result.tracks == [] and result.skipped[0].reason == "refused_type"

    def test_builders_do_not_change_the_default_map(self):
        stanzas = [_stanza("hic1", "bigWig", "https://example.com/1.bw")]
        build_tracks(stanzas, RenderOptions(builders={"bigWig": HiCSpec}))
        assert isinstance(build_tracks(stanzas).tracks[0], gos.Track)

    @pytest.mark.parametrize("builder", [None, dict, "BigWigSpec"])
    def test_builder_must_be_a_trackspec_subclass(self, builder):
        with pytest.raises(ValueError, match="TrackSpec subclass"):
            RenderOptions(builders={"bigWig": builder})

    def test_none_builder_points_to_refuse(self):
        with pytest.raises(ValueError, match="use refuse"):
            RenderOptions(builders={"bam": None})

    def test_options_copy_the_callers_dicts(self):
        refuse = {"bam": "no"}
        options = RenderOptions(refuse=refuse)
        refuse["bigWig"] = "no"
        assert dict(options.refuse) == {"bam": "no"}


def _all_ids(node):
    """Every "id" in a spec dict, depth first."""
    ids = []
    if isinstance(node, dict):
        if "id" in node:
            ids.append(node["id"])
        for value in node.values():
            ids.extend(_all_ids(value))
    elif isinstance(node, list):
        for item in node:
            ids.extend(_all_ids(item))
    return ids


class TestLayoutOptions:
    def test_width_and_height_reach_tracks_and_views(self, mixed_stanzas):
        tracks = [t.to_dict() for t in build_tracks(mixed_stanzas, RenderOptions(width=600, height=30)).tracks]
        bigwig, hic, multiwig, interact = tracks
        assert (bigwig["width"], bigwig["height"]) == (600, 30)
        assert (hic["width"], hic["height"]) == (600, 600)
        assert (multiwig["width"], multiwig["height"]) == (600, 30)
        assert all(t["width"] == 600 for t in multiwig["tracks"])
        assert (interact["width"], interact["height"]) == (600, 30)

    def test_prefix_reaches_every_id(self, mixed_stanzas):
        spec = compile_track_stanzas(mixed_stanzas, options=RenderOptions(prefix="left-")).to_dict()
        ids = _all_ids(spec)
        assert ids and all(i.startswith("left-") for i in ids)
        assert "left-view-group" in ids and "left-track-child1" in ids and "left-view-hic1" in ids

    def test_two_prefixes_give_unique_ids(self, mixed_stanzas):
        left = build_tracks(mixed_stanzas, RenderOptions(prefix="left-")).tracks
        right = build_tracks(mixed_stanzas, RenderOptions(prefix="right-")).tracks
        ids = _all_ids(gos.horizontal(gos.vertical(*left), gos.vertical(*right)).to_dict())
        assert len(ids) == len(set(ids))

    def test_hic_colorscale_option(self, mixed_stanzas):
        hic = build_tracks(mixed_stanzas, RenderOptions(hic_colorscale="viridis")).tracks[1].to_dict()
        assert hic["tracks"][0]["color"]["range"] == "viridis"

    def test_hic_colorscale_wins_over_colorblind(self, mixed_stanzas):
        options = RenderOptions(colorblind=True, hic_colorscale="grey")
        hic = build_tracks(mixed_stanzas, options).tracks[1].to_dict()
        assert hic["tracks"][0]["color"]["range"] == "grey"

    @pytest.mark.parametrize("visibility,expected", [("dense", 100), ("full", 25), ("pack", 50)])
    def test_visibility_scale_option(self, visibility, expected):
        stanzas = [_stanza("bw1", "bigWig", "https://example.com/1.bw", visibility=visibility)]
        options = RenderOptions(visibility_scale={"dense": 2.0, "full": 0.5})
        assert build_tracks(stanzas, options).tracks[0].to_dict()["height"] == expected

    @pytest.mark.parametrize("kwargs,match", [
        ({"width": 0}, "positive"),
        ({"height": -5}, "positive"),
        ({"visibility_scale": {"hide": 1.0}}, "hide"),
        ({"visibility_scale": {"dense": -1.0}}, "negative"),
        ({"hic_colorscale": "rainbow"}, "hic_colorscale"),
    ])
    def test_invalid_layout_options_raise(self, kwargs, match):
        with pytest.raises(ValueError, match=match):
            RenderOptions(**kwargs)


class TestColorblindPalette:
    def test_palette_is_glasbey_cool(self):
        import colorcet
        assert COLORBLIND_PALETTE == tuple(colorcet.glasbey_cool)

    def test_palette_is_hex_colors(self):
        assert len(COLORBLIND_PALETTE) == 256
        assert all(c.startswith("#") and len(c) == 7 for c in COLORBLIND_PALETTE)


class TestPaletteOrder:
    """Which tracks take a palette color. Callers that draw two panels rely on this."""

    PALETTE = ("#000001", "#000002", "#000003", "#000004", "#000005")

    def _colors(self, stanzas, **kwargs):
        """Map each drawn track's id to its single color, looking inside views too."""
        result = build_tracks(stanzas, RenderOptions(palette=self.PALETTE, **kwargs))
        colors = {}
        for track in result.tracks:
            spec = track.to_dict()
            for node in [spec, *spec.get("tracks", [])]:
                channel = node.get("color") or node.get("stroke") or {}
                if "id" in node and "value" in channel:
                    colors[node["id"]] = channel["value"]
        return colors

    def test_two_panels_get_the_same_colors(self, mixed_stanzas):
        left = self._colors(mixed_stanzas, prefix="left-", width=600)
        right = self._colors(mixed_stanzas, prefix="right-", width=300, height=20)
        assert {k.removeprefix("left-"): v for k, v in left.items()} == \
               {k.removeprefix("right-"): v for k, v in right.items()}

    def test_which_tracks_take_a_color(self):
        stanzas = [
            _stanza("hidden", "bigWig", "https://example.com/1.bw", visibility="hide"),  # takes #000001
            _stanza("badurl", "bigBed", "https://example.com/1.bb"),                   # takes #000002
            _stanza("hic1", "hic", "https://higlass.example.com/api/v1/tileset_info/?d=hic"),  # none
            _stanza("refused", "bam", "https://example.com/1.bam"),                    # none
            _stanza("odd", "bigChain", "https://example.com/1.bb"),                    # none
            _stanza("drawn", "bigWig", "https://example.com/2.bw"),                    # takes #000003
        ]
        assert self._colors(stanzas, refuse={"bam": "no"}) == {"track-drawn": "#000003"}


class TestHiCHighlightOption:
    def test_highlight_reaches_every_hic_view(self, mixed_stanzas):
        stanzas = mixed_stanzas + [_stanza("hic2", "hic", "https://higlass.example.com/api/v1/tileset_info/?d=hic2")]
        result = build_tracks(stanzas, RenderOptions(hic_highlight=("chr7", 100, 200), prefix="right-"))
        views = [t.to_dict() for t in result.tracks if t.to_dict()["id"].startswith("right-view-hic")]
        assert [[t["id"] for t in v["tracks"]] for v in views] == [
            ["right-track-hic1", "right-highlight-hic1"],
            ["right-track-hic2", "right-highlight-hic2"],
        ]

    def test_no_highlight_by_default(self, mixed_stanzas):
        hic = build_tracks(mixed_stanzas).tracks[1].to_dict()
        assert [t["id"] for t in hic["tracks"]] == ["track-hic1"]

    def test_highlight_spec_is_valid(self, mixed_stanzas):
        view = compile_track_stanzas(mixed_stanzas, options=RenderOptions(hic_highlight=("chr7", 100, 200)))
        gos.View.from_dict(view.to_dict())

    def test_highlight_list_is_stored_as_tuple(self):
        assert RenderOptions(hic_highlight=["chr7", 100, 200]).hic_highlight == ("chr7", 100, 200)

    def test_invalid_highlight_raises(self):
        with pytest.raises(ValueError, match="hic_highlight"):
            RenderOptions(hic_highlight=("chr7", 200, 100))


def _multiwig(visibility, member_visibility=None):
    child_extra = {} if member_visibility is None else {"visibility": member_visibility}
    container = {"track": "group", "container": "multiWig", "type": "bigWig",
                 "shortLabel": "group", "longLabel": "group"}
    if visibility is not None:
        container["visibility"] = visibility
    child = _stanza("child1", "bigWig", "https://example.com/c1.bw", parent="group")
    child.pop("visibility")
    child.update(child_extra)
    return [container, child]


class TestVisibilityOptions:
    def test_multiwig_height_is_base_height_by_default(self):
        view = build_tracks(_multiwig("full"), RenderOptions(height=40)).tracks[0].to_dict()
        assert view["height"] == 40

    @pytest.mark.parametrize("visibility,expected", [("dense", 40), ("full", 60), ("pack", 40)])
    def test_scale_multiwig_height(self, visibility, expected):
        options = RenderOptions(height=40, scale_multiwig_height=True)
        view = build_tracks(_multiwig(visibility), options).tracks[0].to_dict()
        assert view["height"] == expected

    def test_scale_multiwig_height_uses_visibility_scale(self):
        options = RenderOptions(height=40, scale_multiwig_height=True, visibility_scale={"full": 2.0})
        assert build_tracks(_multiwig("full"), options).tracks[0].to_dict()["height"] == 80

    def test_stanza_without_visibility_is_dense_by_default(self):
        stanza = _stanza("bw1", "bigWig", "https://example.com/1.bw")
        stanza.pop("visibility")
        assert build_tracks([stanza], RenderOptions(height=40)).tracks[0].to_dict()["height"] == 40

    def test_default_visibility_option(self):
        stanza = _stanza("bw1", "bigWig", "https://example.com/1.bw")
        stanza.pop("visibility")
        result = build_tracks([stanza], RenderOptions(height=40, default_visibility="full"))
        assert result.tracks[0].to_dict()["height"] == 60

    def test_default_visibility_applies_to_multiwig_containers(self):
        options = RenderOptions(height=40, scale_multiwig_height=True, default_visibility="full")
        assert build_tracks(_multiwig(None), options).tracks[0].to_dict()["height"] == 60

    def test_default_visibility_hide_leaves_unmarked_tracks_out(self):
        stanza = _stanza("bw1", "bigWig", "https://example.com/1.bw")
        stanza.pop("visibility")
        result = build_tracks([stanza], RenderOptions(default_visibility="hide"))
        assert result.tracks == [] and result.skipped == []

    def test_invalid_default_visibility_raises(self):
        with pytest.raises(ValueError, match="default_visibility"):
            RenderOptions(default_visibility="expanded")


class TestMultiWigTitle:
    """A multiWig view is titled with its container's shortLabel, like the UCSC browser."""

    def test_title_is_the_container_short_label(self, mock_multiwig_hierarchy):
        view = build_tracks(mock_multiwig_hierarchy).tracks[0].to_dict()
        assert view["title"] == "Overlay Group"
        assert view["id"] == "view-multiwig_parent"

    def test_title_falls_back_to_the_track_name(self, mock_multiwig_hierarchy):
        del mock_multiwig_hierarchy[0]["shortLabel"]
        view = build_tracks(mock_multiwig_hierarchy).tracks[0].to_dict()
        assert view["title"] == "multiwig_parent"
