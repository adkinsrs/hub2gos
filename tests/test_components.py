"""Unit tests for hub2gos.components module."""

import pytest
import gosling as gos
from hub2gos.components import (
    BamSpec,
    BigWigSpec,
    BedSpec,
    BigInteractSpec,
    HiCSpec,
    VcfSpec,
    TRACK_DEFAULT_WIDTH,
    TRACK_DEFAULT_HEIGHT,
)
from hub2gos.exceptions import TrackUrlError

TEST_URL = "https://example.com/test_file"
BIGWIG_URL = "https://example.com/test.bw"


# ---------------------------------------------------------------------------
# Shared constructor / base-class behaviour
# ---------------------------------------------------------------------------

class TestTrackSpecConstructor:
    """Tests for the shared TrackSpec.__init__ logic."""

    def test_default_color_is_steelblue(self):
        spec = BigWigSpec(data_url=TEST_URL)
        assert spec.color == "steelblue"

    def test_custom_color_stored(self):
        spec = BigWigSpec(data_url=TEST_URL, color="red")
        assert spec.color == "red"

    def test_title_defaults_to_empty(self):
        spec = BigWigSpec(data_url=TEST_URL)
        assert spec.title == ""

    def test_ident_falls_back_to_title(self):
        spec = BigWigSpec(data_url=TEST_URL, title="my-track")
        assert spec.ident == "my-track"

    def test_explicit_ident_overrides_title(self):
        spec = BigWigSpec(data_url=TEST_URL, title="my-track", ident="custom-id")
        assert spec.ident == "custom-id"

    def test_visibility_hide_sets_height_zero(self):
        spec = BigWigSpec(data_url=TEST_URL, visibility="hide")
        assert spec.height == 0

    def test_visibility_full_inflates_height(self):
        spec = BigWigSpec(data_url=TEST_URL, visibility="full")
        assert spec.height == TRACK_DEFAULT_HEIGHT * 1.5

    def test_visibility_dense_keeps_base_height(self):
        spec = BigWigSpec(data_url=TEST_URL, visibility="dense")
        assert spec.height == TRACK_DEFAULT_HEIGHT

    def test_data_url_stored(self):
        spec = BigWigSpec(data_url=TEST_URL)
        assert spec.data_url == TEST_URL

    def test_width_and_height_can_be_set(self):
        spec = BigWigSpec(data_url=TEST_URL, width=600, height=30, visibility="dense")
        assert (spec.width, spec.height) == (600, 30)

    def test_custom_visibility_scale(self):
        spec = BigWigSpec(data_url=TEST_URL, height=40, visibility="full", visibility_scale={"full": 2.0})
        assert spec.height == 80

    def test_unlisted_visibility_keeps_base_height(self):
        spec = BigWigSpec(data_url=TEST_URL, visibility="squish")
        assert spec.height == TRACK_DEFAULT_HEIGHT


# ---------------------------------------------------------------------------
# render() behaviour
# ---------------------------------------------------------------------------

class TestTrackSpecRender:
    def test_render_returns_none_when_hidden(self):
        spec = BigWigSpec(data_url=BIGWIG_URL, visibility="hide")
        assert spec.render() is None

    def test_render_returns_track_when_visible(self):
        spec = BigWigSpec(data_url=BIGWIG_URL, visibility="full")
        result = spec.render()
        assert result is not None

    def test_render_with_prefix(self):
        spec = BigWigSpec(data_url=BIGWIG_URL, ident="bw1", visibility="full")
        track = spec.render(prefix="genome-")
        # The gosling Track object should serialise with the prefixed id
        spec_dict = track.to_dict()
        assert spec_dict.get("id") == "genome-track-bw1"


# ---------------------------------------------------------------------------
# BigWigSpec
# ---------------------------------------------------------------------------

class TestBigWigSpec:
    @pytest.fixture
    def spec(self):
        return BigWigSpec(data_url=TEST_URL, title="BigWig Track", ident="bw1")

    def test_get_encoding_returns_gos_track(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert isinstance(track, gos.Track)

    def test_data_type_is_bigwig(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        d = track.to_dict()
        assert d["data"]["type"] == "bigwig"

    def test_data_url_in_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["url"] == TEST_URL

    def test_mark_is_area(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["mark"] == "area"

    def test_title_set_when_not_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=False)
        assert track.to_dict().get("title") == "BigWig Track"

    def test_title_absent_when_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=True)
        assert "title" not in track.to_dict()

    def test_id_uses_prefix_and_ident(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, prefix="pfx-")
        assert track.to_dict()["id"] == "pfx-track-bw1"

    def test_has_x_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert "x" in track.to_dict()

    def test_has_y_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert "y" in track.to_dict()

    def test_has_tooltip(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert "tooltip" in track.to_dict()


# ---------------------------------------------------------------------------
# BedSpec
# ---------------------------------------------------------------------------

class TestBedSpec:
    @pytest.fixture
    def spec(self):
        return BedSpec(data_url=TEST_URL, title="BED Track", ident="bed1")

    def test_get_encoding_returns_gos_track(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert isinstance(track, gos.Track)

    def test_data_type_is_bed(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["type"] == "bed"

    def test_data_url_in_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["url"] == TEST_URL

    def test_index_url_appends_tbi(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["indexUrl"] == f"{TEST_URL}.tbi"

    def test_mark_is_rect(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["mark"] == "rect"

    def test_title_set_when_not_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=False)
        assert track.to_dict().get("title") == "BED Track"

    def test_title_absent_when_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=True)
        assert "title" not in track.to_dict()


# ---------------------------------------------------------------------------
# BigInteractSpec
# ---------------------------------------------------------------------------

class TestBigInteractSpec:
    @pytest.fixture
    def spec(self):
        return BigInteractSpec(data_url=TEST_URL, title="Interact Track", ident="bi1")

    def test_get_encoding_returns_gos_track(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert isinstance(track, gos.Track)

    def test_data_type_is_beddb(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["type"] == "beddb"

    def test_data_url_in_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["url"] == TEST_URL

    def test_mark_is_withinLink(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["mark"] == "withinLink"

    def test_genomic_fields_present(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        genomic_fields = track.to_dict()["data"]["genomicFields"]
        names = [f["name"] for f in genomic_fields]
        assert "start" in names
        assert "end" in names

    def test_title_set_when_not_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=False)
        assert track.to_dict().get("title") == "Interact Track"

    def test_title_absent_when_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=True)
        assert "title" not in track.to_dict()


# ---------------------------------------------------------------------------
# HiCSpec
# ---------------------------------------------------------------------------

class TestHiCSpec:
    @pytest.fixture
    def spec(self):
        return HiCSpec(data_url=TEST_URL, title="HiC Track", ident="hic1")

    def test_get_encoding_returns_gos_track(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert isinstance(track, gos.Track)

    def test_data_type_is_matrix(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["type"] == "matrix"

    def test_data_url_in_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["url"] == TEST_URL

    def test_mark_is_bar(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["mark"] == "bar"

    def test_color_field_is_value(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["color"]["field"] == "value"

    def test_title_set_when_not_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=False)
        assert track.to_dict().get("title") == "HiC Track"

    def test_title_absent_when_child(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT, is_child=True)
        assert "title" not in track.to_dict()


# ---------------------------------------------------------------------------
# BamSpec (WIP — tests document current behaviour without being overly strict)
# ---------------------------------------------------------------------------

class TestBamSpec:
    @pytest.fixture
    def spec(self):
        return BamSpec(data_url=TEST_URL, title="BAM Track", ident="bam1")

    def test_get_encoding_returns_gos_track(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert isinstance(track, gos.Track)

    def test_data_type_is_bam(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["type"] == "bam"

    def test_data_url_in_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["url"] == TEST_URL

    def test_index_url_appends_bai(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["indexUrl"] == f"{TEST_URL}.bai"


# ---------------------------------------------------------------------------
# VcfSpec (WIP — tests document current behaviour without being overly strict)
# ---------------------------------------------------------------------------

class TestVcfSpec:
    @pytest.fixture
    def spec(self):
        return VcfSpec(data_url=TEST_URL, title="VCF Track", ident="vcf1")

    def test_get_encoding_returns_gos_track(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert isinstance(track, gos.Track)

    def test_data_type_is_vcf(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["type"] == "vcf"

    def test_data_url_in_encoding(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["url"] == TEST_URL

    def test_index_url_appends_tbi(self, spec):
        track = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["data"]["indexUrl"] == f"{TEST_URL}.tbi"


# ---------------------------------------------------------------------------
# VcfSpec encoding (regression)
# ---------------------------------------------------------------------------

class TestVcfSpecEncoding:
    """Regression: the VCF track was a copy of the BigWig encoding.

    Gosling's VCF data source has no "start", "end", "position" or "value" fields.
    It gives each variant a "POS" (plus "POSEND", "REF", "ALT", "MUTTYPE", ...).
    """

    @pytest.fixture
    def encoding(self):
        spec = VcfSpec(data_url="https://example.com/test.vcf.gz", ident="vcf1")
        return spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT).to_dict()

    def test_mark_is_point(self, encoding):
        """Regression: variants are drawn as points, not as an area."""
        assert encoding["mark"] == "point"

    def test_x_uses_pos_field(self, encoding):
        """Regression: x is the variant position ("POS")."""
        assert encoding["x"]["field"] == "POS"
        assert encoding["x"]["type"] == "genomic"

    def test_exact_encoding(self):
        """gEAR's endpoint tests pin this encoding (TestGoslingVcfTrackFields)."""
        spec = VcfSpec(data_url="https://example.com/test.vcf.gz", color="rgb(1,2,3)", ident="vcf1")
        encoding = spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT).to_dict()
        assert encoding["mark"] == "point"
        assert encoding["x"] == {"field": "POS", "type": "genomic", "axis": "none"}
        assert "y" not in encoding
        assert encoding["color"] == {"value": "rgb(1,2,3)"}
        assert [(t["field"], t["alt"]) for t in encoding["tooltip"]] == [
            ("POS", "Position"), ("REF", "Reference"), ("ALT", "Alternate"), ("MUTTYPE", "Mutation type"),
        ]

    def test_no_fields_that_vcf_data_lacks(self, encoding):
        """Regression: no encoding refers to a field the VCF data source does not produce."""
        used = {
            channel["field"]
            for channel in [encoding.get(key) for key in ("x", "xe", "y", "color")]
            if isinstance(channel, dict) and "field" in channel
        }
        assert used.isdisjoint({"start", "end", "position", "value"})


# ---------------------------------------------------------------------------
# x-axis option
# ---------------------------------------------------------------------------

ALL_SPEC_CLASSES = [BamSpec, BigWigSpec, BedSpec, BigInteractSpec, HiCSpec, VcfSpec]


class TestXAxisOption:
    @pytest.mark.parametrize("spec_class", ALL_SPEC_CLASSES)
    def test_default_axis_is_none(self, spec_class):
        track = spec_class(data_url=TEST_URL).get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["x"]["axis"] == "none"

    @pytest.mark.parametrize("spec_class", ALL_SPEC_CLASSES)
    def test_axis_can_be_set(self, spec_class):
        track = spec_class(data_url=TEST_URL, x_axis="top").get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["x"]["axis"] == "top"

    def test_invalid_axis_raises(self):
        with pytest.raises(ValueError, match="x_axis"):
            BigWigSpec(data_url=TEST_URL, x_axis="left")


# ---------------------------------------------------------------------------
# gos_* options
# ---------------------------------------------------------------------------

class TestGosOptions:
    def test_defaults_to_empty_dict(self):
        assert BigWigSpec(data_url=TEST_URL).gos_options == {}

    def test_stored_as_given(self):
        spec = BigWigSpec(data_url=TEST_URL, gos_options={"gos_flip": "true"})
        assert spec.gos_options == {"gos_flip": "true"}


# ---------------------------------------------------------------------------
# BigInteractSpec encoding (ported from gEAR)
# ---------------------------------------------------------------------------

class TestBigInteractEncoding:
    def _encode(self, **kwargs):
        spec = BigInteractSpec(data_url=TEST_URL, color="rgb(1,2,3)", **kwargs)
        return spec.get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT).to_dict()

    def test_arcs_use_stroke_color(self):
        encoding = self._encode()
        assert encoding["stroke"] == {"value": "rgb(1,2,3)"}
        assert encoding["strokeWidth"] == {"value": 1}

    def test_value_fields_include_chromosome_and_strand(self):
        value_fields = self._encode()["data"]["valueFields"]
        assert {"index": 0, "name": "chr", "type": "nominal"} in value_fields
        assert {"index": 3, "name": "strand", "type": "nominal"} in value_fields

    def test_not_flipped_by_default(self):
        assert self._encode()["y"]["flip"] is False

    @pytest.mark.parametrize("value", ["true", "TRUE", "yes", "1"])
    def test_gos_flip_flips_arcs(self, value):
        assert self._encode(gos_options={"gos_flip": value})["y"]["flip"] is True

    @pytest.mark.parametrize("value", ["false", "no", "0", ""])
    def test_gos_flip_false_values(self, value):
        assert self._encode(gos_options={"gos_flip": value})["y"]["flip"] is False


# ---------------------------------------------------------------------------
# HiC colour scale
# ---------------------------------------------------------------------------

class TestHiCColorscale:
    def test_default_is_bupu(self):
        track = HiCSpec(data_url=TEST_URL).get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["color"]["range"] == "bupu"

    def test_colorscale_can_be_set(self):
        track = HiCSpec(data_url=TEST_URL, colorscale="cividis").get_encoding(TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT)
        assert track.to_dict()["color"]["range"] == "cividis"

    def test_unknown_colorscale_raises(self):
        with pytest.raises(ValueError, match="colorscale"):
            HiCSpec(data_url=TEST_URL, colorscale="rainbow")


# ---------------------------------------------------------------------------
# URL checks
# ---------------------------------------------------------------------------

class TestUrlCheck:
    @pytest.mark.parametrize("spec_class,url", [
        (BigWigSpec, "https://example.com/a.bw"),
        (BigWigSpec, "https://example.com/a.bigWig"),
        (BedSpec, "https://example.com/a.bed.gz"),
        (VcfSpec, "https://example.com/a.vcf.gz"),
        (BamSpec, "https://example.com/a.bam"),
        (BigInteractSpec, "https://higlass.example.com/api/v1/tileset_info/?d=abc"),
        (HiCSpec, "https://higlass.example.com/api/v1/tileset_info/?d=abc"),
    ])
    def test_valid_urls_pass(self, spec_class, url):
        assert spec_class(data_url=url).check_url() is True

    def test_query_string_after_extension_passes(self):
        assert BigWigSpec(data_url="https://example.com/a.bw?token=xyz").check_url() is True

    @pytest.mark.parametrize("spec_class,url", [
        (BigWigSpec, "https://example.com/a.bed.gz"),
        (BedSpec, "https://example.com/a.bb"),
        (VcfSpec, "https://example.com/a.vcf"),
        (BamSpec, "https://example.com/a.cram"),
    ])
    def test_wrong_extension_fails(self, spec_class, url):
        assert spec_class(data_url=url).check_url() is False

    @pytest.mark.parametrize("url", ["data/a.bw", "ftp://example.com/a.bw", "", None])
    def test_non_http_url_fails(self, url):
        assert BigWigSpec(data_url=url).check_url() is False

    def test_warn_mode_logs_track_and_reason(self, caplog):
        spec = BigWigSpec(data_url="data/a.bw", ident="bw1")
        with caplog.at_level("WARNING", logger="hub2gos"):
            assert spec.render() is None
        assert "bw1" in caplog.text
        assert "http" in caplog.text

    def test_error_mode_raises(self):
        spec = BedSpec(data_url="https://example.com/a.bb", ident="bed1", url_check="error")
        with pytest.raises(TrackUrlError, match="bed1"):
            spec.render()

    @pytest.mark.parametrize("value", ["ignore", "warn"])
    def test_invalid_url_check_value_raises(self, value):
        with pytest.raises(ValueError, match="url_check"):
            BigWigSpec(data_url=BIGWIG_URL, url_check=value)
