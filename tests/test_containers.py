"""Unit tests for hub2gos.containers module."""

import pytest
import gosling as gos
from hub2gos.containers import ViewSpec, MultiWigSpec, HiCViewSpec
from hub2gos.components import BigWigSpec, HiCSpec, TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT

TEST_URL = "https://example.com/test_file.bw"
HIC_URL = "https://higlass.example.com/api/v1/tileset_info/?d=hic"


# ---------------------------------------------------------------------------
# ViewSpec
# ---------------------------------------------------------------------------

class TestViewSpec:
    @pytest.fixture
    def view(self):
        return ViewSpec(title="My View", ident="view1")

    def test_title_stored(self, view):
        assert view.title == "My View"

    def test_ident_stored(self, view):
        assert view.ident == "view1"

    def test_ident_falls_back_to_title(self):
        view = ViewSpec(title="fallback")
        assert view.ident == "fallback"

    def test_default_visibility_is_full(self):
        view = ViewSpec()
        assert view.visibility == "full"

    def test_default_width_is_condensed(self):
        view = ViewSpec()
        assert view.width == TRACK_DEFAULT_WIDTH

    def test_default_height_is_condensed(self):
        view = ViewSpec()
        assert view.height == TRACK_DEFAULT_HEIGHT

    def test_members_starts_empty(self, view):
        assert view.members == []

    def test_add_member_appends_track(self, view):
        track = BigWigSpec(data_url=TEST_URL, ident="bw1")
        view.add_member(track)
        assert len(view.members) == 1
        assert view.members[0] is track

    def test_add_multiple_members(self, view):
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw1"))
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw2"))
        assert len(view.members) == 2


# ---------------------------------------------------------------------------
# MultiWigSpec — render()
# ---------------------------------------------------------------------------

class TestMultiWigSpec:
    @pytest.fixture
    def two_track_view(self):
        view = MultiWigSpec(title="Multi View", ident="mv1")
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw1", title="Track 1"))
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw2", title="Track 2"))
        return view

    @pytest.fixture
    def single_track_view(self):
        view = MultiWigSpec(title="Single View", ident="sv1")
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw1", title="Track 1"))
        return view

    def test_render_returns_none_when_hidden(self):
        view = MultiWigSpec(title="Hidden", ident="h1", visibility="hide")
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw1"))
        assert view.render() is None

    def test_render_returns_object_when_visible(self, single_track_view):
        result = single_track_view.render()
        assert result is not None

    def test_render_result_is_gos_object(self, two_track_view):
        result = two_track_view.render()
        # gosling-python overlay produces a View-like object with to_dict()
        assert hasattr(result, "to_dict")

    def test_render_title_in_dict(self, two_track_view):
        result = two_track_view.render()
        d = result.to_dict()
        assert d.get("title") == "Multi View"

    def test_render_id_uses_ident(self, two_track_view):
        result = two_track_view.render()
        d = result.to_dict()
        assert d.get("id") == "view-mv1"

    def test_render_id_uses_prefix(self, two_track_view):
        result = two_track_view.render(prefix="mm10-")
        d = result.to_dict()
        assert d.get("id") == "mm10-view-mv1"

    def test_render_width_in_dict(self, two_track_view):
        result = two_track_view.render()
        d = result.to_dict()
        assert d.get("width") == TRACK_DEFAULT_WIDTH

    def test_render_height_in_dict(self, two_track_view):
        result = two_track_view.render()
        d = result.to_dict()
        assert d.get("height") == TRACK_DEFAULT_HEIGHT

    def test_render_has_opacity(self, two_track_view):
        result = two_track_view.render()
        d = result.to_dict()
        assert d.get("opacity", {}).get("value") == 0.5

    def test_render_tracks_count_matches_members(self, two_track_view):
        result = two_track_view.render()
        d = result.to_dict()
        # gosling overlay serialises children under "tracks"
        tracks = d.get("tracks", [])
        assert len(tracks) == 2

    def test_first_member_retains_y_axis(self, two_track_view):
        """Only subsequent members should have their y-axis suppressed."""
        result = two_track_view.render()
        d = result.to_dict()
        first_track = d["tracks"][0]
        assert first_track.get("y", {}).get("axis") != "none"

    def test_subsequent_members_have_y_axis_none(self, two_track_view):
        """Members after the first should have y axis set to 'none'."""
        result = two_track_view.render()
        d = result.to_dict()
        second_track = d["tracks"][1]
        assert second_track.get("y", {}).get("axis") == "none"


# ---------------------------------------------------------------------------
# MultiWigSpec — members that fail the URL check
# ---------------------------------------------------------------------------

class TestMultiWigUrlCheck:
    def test_member_with_bad_url_is_left_out(self):
        view = MultiWigSpec(title="Multi View", ident="mv1")
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="good"))
        view.add_member(BigWigSpec(data_url="https://example.com/bad.txt", ident="bad"))
        rendered = view.render().to_dict()
        ids = [t["id"] for t in rendered["tracks"]]
        assert ids == ["track-good"]

    def test_all_members_bad_returns_none(self):
        view = MultiWigSpec(title="Multi View", ident="mv1")
        view.add_member(BigWigSpec(data_url="https://example.com/bad.txt", ident="bad"))
        assert view.render() is None


# ---------------------------------------------------------------------------
# HiCViewSpec
# ---------------------------------------------------------------------------

class TestHiCViewSpec:
    @pytest.fixture
    def view(self):
        view = HiCViewSpec(title="Contacts", ident="hic1")
        view.add_member(HiCSpec(data_url=HIC_URL, ident="hic1"))
        return view

    def test_render_is_square(self, view):
        rendered = view.render().to_dict()
        assert rendered["width"] == rendered["height"] == view.width

    def test_render_ids(self, view):
        rendered = view.render(prefix="left-").to_dict()
        assert rendered["id"] == "left-view-hic1"
        assert rendered["tracks"][0]["id"] == "left-track-hic1"

    def test_title_is_on_view(self, view):
        rendered = view.render().to_dict()
        assert rendered["title"] == "Contacts"
        assert "title" not in rendered["tracks"][0]

    def test_hidden_returns_none(self):
        view = HiCViewSpec(title="Contacts", ident="hic1", visibility="hide")
        view.add_member(HiCSpec(data_url=HIC_URL, ident="hic1"))
        assert view.render() is None

    def test_needs_exactly_one_hic_member(self):
        view = HiCViewSpec(title="Contacts", ident="hic1")
        with pytest.raises(ValueError, match="HiCSpec"):
            view.render()
        view.add_member(BigWigSpec(data_url=TEST_URL, ident="bw1"))
        with pytest.raises(ValueError, match="HiCSpec"):
            view.render()

    def test_caller_can_overlay_a_highlight(self, view):
        """gEAR adds its gene highlight by appending a track to the view's overlay."""
        rendered = view.render()
        highlight = gos.Track(
            data=gos.JsonData(
                type="json",
                values=[{"c": "chr1", "x": 1, "xe": 2, "y": 1, "ye": 2}],
                chromosomeField="c",
                genomicFields=["x", "xe", "y", "ye"],
            )
        ).mark_bar().encode(
            x=gos.X(field="x", type="genomic"),
            xe=gos.Xe(field="xe", type="genomic"),
            y=gos.Y(field="y", type="genomic"),
            ye=gos.Ye(field="ye", type="genomic"),
        )
        spec = rendered.to_dict()
        spec["tracks"].append(highlight.to_dict())
        # The combined view still validates against the Gosling schema.
        gos.View.from_dict(spec)


class TestHiCViewHighlight:
    @pytest.fixture
    def view(self):
        view = HiCViewSpec(title="Contacts", ident="hic1", highlight=("chr7", 100000, 200000))
        view.add_member(HiCSpec(data_url=HIC_URL, ident="hic1"))
        return view

    def test_no_highlight_by_default(self):
        view = HiCViewSpec(title="Contacts", ident="hic1")
        view.add_member(HiCSpec(data_url=HIC_URL, ident="hic1"))
        assert len(view.render().to_dict()["tracks"]) == 1

    def test_highlight_box_is_overlaid_on_the_matrix(self, view):
        tracks = view.render(prefix="left-").to_dict()["tracks"]
        assert [t["id"] for t in tracks] == ["left-track-hic1", "left-highlight-hic1"]
        box = tracks[1]
        assert box["data"]["values"] == [{"chrom": "chr7", "x": 100000, "xe": 200000, "y": 100000, "ye": 200000}]
        assert box["mark"] == "bar"
        assert box["color"] == {"value": "yellow"}
        assert box["opacity"] == {"value": 0.2}
        assert box["stroke"] == {"value": "yellow"}
        assert box["strokeWidth"] == {"value": 4}

    def test_view_with_highlight_stays_square(self, view):
        rendered = view.render().to_dict()
        assert rendered["width"] == rendered["height"] == view.width

    def test_chromosome_name_kept_as_written(self):
        view = HiCViewSpec(title="Contacts", ident="hic1", highlight=("7", 1, 2))
        view.add_member(HiCSpec(data_url=HIC_URL, ident="hic1"))
        assert view.render().to_dict()["tracks"][1]["data"]["values"][0]["chrom"] == "7"

    @pytest.mark.parametrize("highlight", [
        ("chr7", 200, 100), ("chr7", 100, 100), ("chr7", -1, 10), ("", 1, 2),
        ("chr7", 1.5, 2), ("chr7", True, 2), ("chr7", 1), "chr7:1-2",
    ])
    def test_invalid_highlight_raises(self, highlight):
        with pytest.raises(ValueError, match="highlight"):
            HiCViewSpec(title="Contacts", ident="hic1", highlight=highlight)
