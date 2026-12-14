"""Unit tests for hub2gos.parser module."""

import socket
from urllib.parse import urljoin

import pytest
import requests
from pathlib import Path
from unittest.mock import patch, MagicMock
from hub2gos.parser import (
    _is_safe_public_http_url,
    _normalize_track_dict,
    _parse_track_stanzas,
    _get_parent,
    _read_contents,
    _join_path,
    parse_hub_from_file,
    parse_tracks_from_trackdb,
    validate_hub_contents,
    validate_track_contents,
    fetch_trackdb_path,
    load_hub,
)
from hub2gos.exceptions import HubValidationError
from hub2gos.parser import MAX_REDIRECTS

DATA_DIR = Path(__file__).parent / "data"
DATA_URL = "https://raw.githubusercontent.com/adkinsrs/hub2gos/refs/heads/main/tests/data"  # Not currently used. MagicMock is used instead

class TestParserFunctions:

    def test_parse_hub_from_file(self):
        hub_path = DATA_DIR / "oneFileMode" / "hub.txt"
        if not hub_path.exists():
            pytest.skip("Test data not found")

        hub_txt = hub_path.read_text()
        hub_json, track_stanzas = parse_hub_from_file(hub_txt)

        assert isinstance(hub_json, dict)
        assert "hub" in hub_json
        assert isinstance(track_stanzas, list)
        assert len(track_stanzas) > 0

    def test_parse_tracks_from_trackdb(self):
        trackdb_path = DATA_DIR / "normalMode" / "mm10" / "trackDb.txt"
        if not trackdb_path.exists():
            pytest.skip("Test data not found")

        trackdb_txt = trackdb_path.read_text()
        # Resolve every host to a public address and answer every HEAD with 404, so nothing touches the network.
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
        with patch("hub2gos.parser.socket.getaddrinfo", return_value=public), \
             patch("hub2gos.parser.requests.head", side_effect=_FakeServer({}).head):
            tracks = parse_tracks_from_trackdb(trackdb_txt, "http://example.com/")

        assert isinstance(tracks, list)
        assert len(tracks) > 0
        assert "track" in tracks[0]

    def test_fetch_trackdb_path(self):
        genomes_txt = "genome mm10\ntrackDb mm10/trackDb.txt\n"
        path = fetch_trackdb_path(genomes_txt, "mm10")
        assert path == "mm10/trackDb.txt"

    def test_fetch_trackdb_path_raises_value_error(self):
        genomes_txt = "genome mm10\ntrackDb mm10/trackDb.txt\n"
        with pytest.raises(ValueError):
            fetch_trackdb_path(genomes_txt, "hg38")

class TestFetchTrackdbPathStanzas:
    """Regression: genomes.txt stanzas are not always "genome" followed directly by "trackDb"."""

    def test_trackdb_not_on_line_after_genome(self):
        """Regression: a trackDb line later in the stanza is found."""
        genomes_txt = (
            "genome mm10\n"
            "twoBitPath mm10/mm10.2bit\n"
            "trackDb mm10/trackDb.txt\n"
        )
        assert fetch_trackdb_path(genomes_txt, "mm10") == "mm10/trackDb.txt"

    def test_assembly_name_prefix_does_not_match(self):
        """Regression: asking for "mm1" must not match the "mm10" stanza."""
        genomes_txt = "genome mm10\ntrackDb mm10/trackDb.txt\n"
        with pytest.raises(ValueError):
            fetch_trackdb_path(genomes_txt, "mm1")

    def test_picks_the_requested_stanza_among_several(self):
        """Regression: with several stanzas, the trackDb of the requested one is returned."""
        genomes_txt = (
            "genome hg38\n"
            "trackDb hg38/trackDb.txt\n"
            "\n"
            "genome mm10\n"
            "description Mouse\n"
            "trackDb mm10/trackDb.txt\n"
        )
        assert fetch_trackdb_path(genomes_txt, "mm10") == "mm10/trackDb.txt"


class TestValidateHubContents:

    @pytest.fixture
    def valid_hub_json(self):
        return {
            "hub": "test", "shortLabel": "Test", "longLabel": "Test",
            "email": "a@b.com", "useOneFile": "on", "genome": "mm10"
        }

    def test_valid_contents(self, valid_hub_json):
        assert validate_hub_contents(valid_hub_json) is None

    def test_invalid_missing_hub_field(self):
        hub_json = {"shortLabel": "Test"} # Missing "hub", "genome", etc.
        with pytest.raises(HubValidationError, match="'hub'"):
            validate_hub_contents(hub_json)

    def test_missing_genome_and_genomes_file(self, valid_hub_json):
        valid_hub_json.pop("genome")
        with pytest.raises(HubValidationError, match="genomesFile"):
            validate_hub_contents(valid_hub_json)

    def test_error_is_a_value_error(self):
        # Callers that already catch ValueError keep working.
        with pytest.raises(ValueError):
            validate_hub_contents({})

class TestValidateTrackContents:

    @pytest.fixture
    def valid_track_stanzas(self):
        return [
            {"track": "t1", "type": "bigWig", "shortLabel": "t1",
             "longLabel": "t1", "visibility": "dense", "bigDataUrl": "url"},
            {"track": "t2", "type": "bigWig", "shortLabel": "t2",
             "longLabel": "t2", "visibility": "dense", "bigDataUrl": "url"}
        ]

    def test_valid_contents(self, valid_track_stanzas):
        assert validate_track_contents(valid_track_stanzas) is None

    def test_invalid_missing_data_url_or_container(self):
        track_stanzas = [{
            "track": "t1", "type": "bigWig", "shortLabel": "t1",
            "longLabel": "t1", "visibility": "dense"
        }]
        with pytest.raises(HubValidationError, match="'t1'.*bigDataUrl"):
            validate_track_contents(track_stanzas)

    def test_invalid_unsupported_track_type(self):
        track_stanzas = [{
            "track": "t1", "type": "unsupportedType", "shortLabel": "t1",
            "longLabel": "t1", "visibility": "dense", "bigDataUrl": "url"
        }]
        with pytest.raises(HubValidationError, match="unsupportedType"):
            validate_track_contents(track_stanzas)

    def test_missing_required_field_names_the_field(self):
        track_stanzas = [{
            "track": "t1", "type": "bigWig", "longLabel": "t1",
            "visibility": "dense", "bigDataUrl": "url"
        }]
        with pytest.raises(HubValidationError, match="'shortLabel'"):
            validate_track_contents(track_stanzas)

    def test_allowed_types_narrows_the_list(self, valid_track_stanzas):
        valid_track_stanzas[1]["type"] = "bam"
        validate_track_contents(valid_track_stanzas)  # bam is a valid type by default
        with pytest.raises(HubValidationError, match="unsupported type 'bam'.*bigWig, bigBed"):
            validate_track_contents(valid_track_stanzas, allowed_types=["bigWig", "bigBed"])

    def test_allowed_types_can_add_a_type(self, valid_track_stanzas):
        valid_track_stanzas[0]["type"] = "bigChain"
        validate_track_contents(valid_track_stanzas, allowed_types=["bigWig", "bigChain"])

    def test_parent_must_exist(self, valid_track_stanzas):
        valid_track_stanzas[0]["parent"] = "missing_parent"
        with pytest.raises(HubValidationError, match="missing_parent"):
            validate_track_contents(valid_track_stanzas)

    def test_parent_must_be_a_container(self, valid_track_stanzas):
        valid_track_stanzas[1]["parent"] = "t1"
        with pytest.raises(HubValidationError, match="container"):
            validate_track_contents(valid_track_stanzas)


def _data_track(name, track_type, url, **extra):
    return {"track": name, "type": track_type, "shortLabel": name, "longLabel": name,
            "visibility": "dense", "bigDataUrl": url, **extra}


class TestValidateTrackExtensions:
    """check_extensions rejects a data file Gosling can't read, at upload instead of at every view."""

    CHECKED = ("bigWig", "vcfTabix")

    def test_no_check_by_default(self):
        validate_track_contents([_data_track("signal", "bigWig", "https://example.com/signal.txt")])

    def test_bigwig_with_wrong_ending_is_rejected(self):
        stanzas = [_data_track("signal", "bigWig", "https://example.com/signal.txt")]
        with pytest.raises(HubValidationError) as error:
            validate_track_contents(stanzas, check_extensions=self.CHECKED)
        assert str(error.value) == (
            "Track 'signal' (bigWig) points to 'https://example.com/signal.txt', but Gosling can only read "
            "bigWig files ending in .bw or .bigwig. Please rename the file or fix bigDataUrl and try again."
        )

    def test_vcf_must_be_bgzipped(self):
        stanzas = [_data_track("variants", "vcfTabix", "https://example.com/variants.vcf")]
        with pytest.raises(HubValidationError, match="'variants' \\(vcfTabix\\).*ending in .vcf.gz\\."):
            validate_track_contents(stanzas, check_extensions=self.CHECKED)

    def test_ending_is_case_insensitive_and_ignores_the_query_string(self):
        stanzas = [
            _data_track("a", "bigWig", "https://example.com/a.BW?dl=1"),
            _data_track("b", "vcfTabix", "https://example.com/b.VCF.GZ#top"),
        ]
        validate_track_contents(stanzas, check_extensions=self.CHECKED)

    def test_gos_url_is_checked_instead_of_bigdataurl(self):
        stanza = _data_track("signal", "bigWig", "https://example.com/signal.bw",
                             gos_url="https://example.com/signal.txt")
        with pytest.raises(HubValidationError, match="'https://example.com/signal.txt'.*fix gos_url"):
            validate_track_contents([stanza], check_extensions=self.CHECKED)

    def test_types_not_listed_are_not_checked(self):
        # A bigBed is still .bb at upload; the caller converts it and sets gos_url later.
        stanzas = [_data_track("peaks", "bigBed", "https://example.com/peaks.bb")]
        validate_track_contents(stanzas, check_extensions=self.CHECKED)

    def test_uploaded_file_name_is_checked_instead_of_the_url(self):
        stanzas = [_data_track("signal", "bigWig", "")]
        validate_track_contents(stanzas, check_extensions=self.CHECKED, file_names={"signal": "signal.bigWig"})
        with pytest.raises(HubValidationError, match="points to 'signal.txt'.*upload it again"):
            validate_track_contents(stanzas, check_extensions=self.CHECKED, file_names={"signal": "signal.txt"})

    def test_empty_url_with_no_file_name_is_not_checked(self):
        validate_track_contents([_data_track("signal", "bigWig", "")], check_extensions=self.CHECKED)

    def test_multiwig_container_has_no_file_to_check(self):
        stanzas = [
            {"track": "group", "type": "bigWig", "container": "multiWig", "shortLabel": "Group",
             "longLabel": "Group", "visibility": "dense"},
            _data_track("member", "bigWig", "https://example.com/member.bw", parent="group"),
        ]
        validate_track_contents(stanzas, check_extensions=self.CHECKED)

    def test_type_without_file_endings_is_a_caller_error(self):
        with pytest.raises(ValueError, match="'bigInteract'"):
            validate_track_contents([], check_extensions=["bigInteract"])


class TestIsSafePublicHttpUrl:

    def test_valid_public_url_returns_true(self):
        with patch("hub2gos.parser.socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [(None, None, None, None, ("8.8.8.8", None))]
            assert _is_safe_public_http_url("https://example.com/file.bigWig") is True

    def test_private_ip_returns_false(self):
        with patch("hub2gos.parser.socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [(None, None, None, None, ("192.168.1.1", None))]
            assert _is_safe_public_http_url("https://internal.example.com/file.bigWig") is False

    def test_loopback_ip_returns_false(self):
        with patch("hub2gos.parser.socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [(None, None, None, None, ("127.0.0.1", None))]
            assert _is_safe_public_http_url("https://localhost/file.bigWig") is False

    def test_non_http_scheme_returns_false(self):
        assert _is_safe_public_http_url("ftp://example.com/file.bigWig") is False

    def test_empty_string_returns_false(self):
        assert _is_safe_public_http_url("") is False

    def test_dns_exception_returns_false(self):
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=Exception("DNS failure")):
            assert _is_safe_public_http_url("https://example.com/file.bigWig") is False

    def test_allow_private_urls_allows_local(self):
        with patch("hub2gos.parser.socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [(None, None, None, None, ("127.0.0.1", None))]
            assert _is_safe_public_http_url("http://localhost/file.bigWig", allow_private_urls=True) is True

    def test_allow_private_urls_still_requires_http(self):
        assert _is_safe_public_http_url("file:///etc/passwd", allow_private_urls=True) is False

    def test_environment_variable_no_longer_allows_local(self, monkeypatch):
        """ENVIRONMENT=development used to turn the check off; hub2gos no longer reads it."""
        monkeypatch.setenv("ENVIRONMENT", "development")
        with patch("hub2gos.parser.socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [(None, None, None, None, ("127.0.0.1", None))]
            assert _is_safe_public_http_url("http://localhost/file.bigWig") is False


class TestNormalizeTrackDict:

    @pytest.fixture
    def minimal_track(self):
        return {
            "track": "test_track",
            "type": "bigWig",
            "bigDataUrl": "https://example.com/test.bigWig",
            "shortLabel": "Test",
            "longLabel": "Test Track",
            "visibility": "dense"
        }

    def test_returns_dict(self, minimal_track):
        result = _normalize_track_dict(minimal_track)
        assert isinstance(result, dict)

    def test_preserves_standard_fields(self, minimal_track):
        result = _normalize_track_dict(minimal_track)
        assert result["track"] == "test_track"
        assert result["type"] == "bigWig"
        assert result["bigDataUrl"] == "https://example.com/test.bigWig"

    def test_normalizes_color_to_rgb(self):
        track = {
            "track": "t1", "type": "bigWig", "bigDataUrl": "url",
            "shortLabel": "t1", "longLabel": "t1", "visibility": "dense",
            "color": "31,119,180"
        }
        result = _normalize_track_dict(track)
        assert result["color"] == "rgb(31,119,180)"

    def test_does_not_double_wrap_rgb_color(self):
        track = {
            "track": "t1", "type": "bigWig", "bigDataUrl": "url",
            "shortLabel": "t1", "longLabel": "t1", "visibility": "dense",
            "color": "rgb(31,119,180)"
        }
        result = _normalize_track_dict(track)
        assert result["color"] == "rgb(31,119,180)"

    def test_preserves_gos_fields(self):
        track = {
            "track": "t1", "type": "bigWig", "bigDataUrl": "url",
            "shortLabel": "t1", "longLabel": "t1", "visibility": "dense",
            "gos_height": "100"
        }
        result = _normalize_track_dict(track)
        assert result["gos_height"] == "100"

    def test_missing_track_field_raises_value_error(self):
        track = {"type": "bigWig", "bigDataUrl": "url"}
        with pytest.raises(ValueError):
            _normalize_track_dict(track)

    def test_container_track_returns_early_without_bigdataurl(self):
        track = {
            "track": "container1", "type": "bigWig",
            "shortLabel": "c1", "longLabel": "c1",
            "visibility": "dense", "container": "multiWig"
        }
        result = _normalize_track_dict(track)
        assert "bigDataUrl" not in result
        assert result["container"] == "multiWig"


class _FakeServer:
    """
    Stands in for requests.head. Each URL answers with a status and, for a redirect, a Location.
    Like requests, it follows redirects itself when allow_redirects=True. Every URL it is asked
    for is recorded in .requested, so a test can check which addresses were contacted.
    """

    def __init__(self, routes):
        self.routes = routes
        self.requested = []

    def head(self, url, allow_redirects=True, timeout=None, **kwargs):
        for _ in range(30):  # requests' own redirect limit
            self.requested.append(url)
            status, location = self.routes.get(url, (404, None))
            if not (allow_redirects and location):
                break
            url = urljoin(url, location)
        else:
            raise requests.TooManyRedirects("Exceeded 30 redirects.")
        response = MagicMock()
        response.url = url
        response.status_code = status
        response.is_redirect = location is not None
        response.headers = {"Location": location} if location else {}
        return response


TRACKDB = """track t1
type bigWig
bigDataUrl https://example.com/t1.bw
shortLabel t1
longLabel t1
visibility dense
"""


class TestBigDataUrlRedirectSafety:
    """Regression: resolving a track's bigDataUrl let requests follow redirects on its own.

    Redirect targets were checked only after they had been requested, so a public bigDataUrl that
    redirected to a private address made the server contact that address. Each hop must be checked
    before it is requested, with the same limit on redirects as load_hub.
    """

    ADDRESSES = {"example.com": "93.184.216.34", "cdn.example.com": "93.184.216.35",
                 "internal.example": "10.0.0.5"}

    def _parse(self, server, **options):
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.head", side_effect=server.head):
            return parse_tracks_from_trackdb(TRACKDB, "https://example.com/trackDb.txt", **options)

    def test_redirect_to_a_private_address_is_not_requested(self):
        server = _FakeServer({
            "https://example.com/t1.bw": (302, "http://internal.example/t1.bw"),
            "http://internal.example/t1.bw": (200, None),
        })
        tracks = self._parse(server)
        assert "http://internal.example/t1.bw" not in server.requested
        assert tracks[0]["bigDataUrl"] == "https://example.com/t1.bw"

    def test_allow_private_urls_follows_a_redirect_to_a_private_address(self):
        server = _FakeServer({
            "https://example.com/t1.bw": (302, "http://internal.example/t1.bw"),
            "http://internal.example/t1.bw": (200, None),
        })
        tracks = self._parse(server, allow_private_urls=True)
        assert tracks[0]["bigDataUrl"] == "http://internal.example/t1.bw"

    def test_redirect_to_a_public_address_is_resolved(self):
        server = _FakeServer({
            "https://example.com/t1.bw": (301, "https://cdn.example.com/files/t1.bw"),
            "https://cdn.example.com/files/t1.bw": (200, None),
        })
        tracks = self._parse(server)
        assert tracks[0]["bigDataUrl"] == "https://cdn.example.com/files/t1.bw"

    def test_endless_redirects_give_up_and_keep_the_url_as_written(self):
        server = _FakeServer({"https://example.com/t1.bw": (302, "https://example.com/t1.bw")})
        tracks = self._parse(server)
        assert len(server.requested) == MAX_REDIRECTS + 1
        assert tracks[0]["bigDataUrl"] == "https://example.com/t1.bw"


class TestParseTrackStanzas:

    def test_parses_single_track(self):
        lines = [
            "track test_track",
            "type bigWig",
            "bigDataUrl https://example.com/test.bigWig",
            "shortLabel Test",
            "longLabel Test Track",
            "visibility dense"
        ]
        result = _parse_track_stanzas(lines)
        assert len(result) == 1
        assert result[0]["track"] == "test_track"

    def test_parses_multiple_tracks(self):
        lines = [
            "track track1",
            "type bigWig",
            "bigDataUrl https://example.com/1.bigWig",
            "shortLabel t1",
            "longLabel t1",
            "visibility dense",
            "",
            "track track2",
            "type bigWig",
            "bigDataUrl https://example.com/2.bigWig",
            "shortLabel t2",
            "longLabel t2",
            "visibility dense"
        ]
        result = _parse_track_stanzas(lines)
        assert len(result) == 2
        assert result[1]["track"] == "track2"

    def test_skips_comment_lines(self):
        lines = [
            "# this is a comment",
            "track test_track",
            "type bigWig",
            "bigDataUrl https://example.com/test.bigWig",
            "shortLabel Test",
            "longLabel Test Track",
            "visibility dense"
        ]
        result = _parse_track_stanzas(lines)
        assert len(result) == 1

    def test_skips_blank_lines(self):
        lines = [
            "",
            "track test_track",
            "type bigWig",
            "bigDataUrl https://example.com/test.bigWig",
            "shortLabel Test",
            "longLabel Test Track",
            "visibility dense",
            ""
        ]
        result = _parse_track_stanzas(lines)
        assert len(result) == 1

    def test_parses_gos_fields(self):
        lines = [
            "track test_track",
            "type bigWig",
            "bigDataUrl https://example.com/test.bigWig",
            "shortLabel Test",
            "longLabel Test Track",
            "visibility dense",
            "gos_height 100"
        ]
        result = _parse_track_stanzas(lines)
        assert result[0]["gos_height"] == "100"

    def test_empty_input_returns_empty_list(self):
        result = _parse_track_stanzas([])
        assert result == []


class TestGetParent:

    def test_local_path_returns_parent_dir(self):
        result = _get_parent("/some/path/to/hub.txt")
        assert result == "/some/path/to"

    def test_url_returns_parent_url(self):
        result = _get_parent("https://example.com/hubs/hub.txt", is_url=True)
        assert result == "https://example.com/hubs/"

    def test_local_nested_path(self):
        result = _get_parent("/a/b/c/d/hub.txt")
        assert result == "/a/b/c/d"


class TestReadContents:

    def test_reads_local_file(self, tmp_path):
        test_file = tmp_path / "hub.txt"
        test_file.write_text("hub test\n")
        result = _read_contents(str(test_file))
        assert result == "hub test\n"

    def test_raises_file_not_found_for_missing_local_file(self):
        with pytest.raises(FileNotFoundError):
            _read_contents("/nonexistent/path/hub.txt")

    def test_reads_url(self):
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve({"example.com": "93.184.216.34"})), \
             patch("hub2gos.parser.requests.get", return_value=_response("hub test\n")):
            result = _read_contents("https://example.com/hub.txt", is_url=True)
        assert result == "hub test\n"

    def test_url_raises_on_bad_status(self):
        mock_response = _response(status=404)
        mock_response.raise_for_status.side_effect = Exception("404")
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve({"example.com": "93.184.216.34"})), \
             patch("hub2gos.parser.requests.get", return_value=mock_response):
            with pytest.raises(Exception):
                _read_contents("https://example.com/hub.txt", is_url=True)


ONE_FILE_HUB = """hub test_hub
shortLabel Test hub
longLabel Test hub
email someone@example.com
useOneFile on
genome mm10

track t1
type bigWig
bigDataUrl https://example.com/t1.bw
shortLabel t1
longLabel t1
visibility dense
"""

STANDARD_HUB_WITH_PRIVATE_GENOMES = """hub test_hub
shortLabel Test hub
longLabel Test hub
email someone@example.com
genomesFile http://internal.example/genomes.txt
"""


def _response(text="", status=200, location=None):
    """A fake requests.Response: a page, or a redirect when location is given."""
    response = MagicMock()
    response.status_code = status
    response.text = text
    response.is_redirect = location is not None
    response.headers = {"Location": location} if location else {}
    return response


def _resolve(addresses):
    """A fake socket.getaddrinfo that resolves each host name to the given IP address."""
    def getaddrinfo(host, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addresses[host], 0))]
    return getaddrinfo


class TestLoadHubRemoteFetchSafety:
    """Regression: load_hub fetched remote hub files with no timeout and no check for private addresses.

    Every network request needs a timeout, and a hub URL from a user must not reach internal hosts
    (loopback, private or link-local addresses), including through genomes.txt or a redirect.
    """

    ADDRESSES = {"example.com": "93.184.216.34", "internal.example": "10.0.0.5"}

    def test_every_fetch_has_a_timeout(self):
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", return_value=_response(ONE_FILE_HUB)) as mock_get:
            load_hub("https://example.com/hub.txt")
        assert mock_get.call_args_list, "expected the hub to be fetched"
        assert all(call.kwargs.get("timeout") for call in mock_get.call_args_list)

    def test_hub_on_a_private_address_is_not_fetched(self):
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", return_value=_response(ONE_FILE_HUB)) as mock_get:
            with pytest.raises(HubValidationError, match="public"):
                load_hub("http://internal.example/hub.txt")
        mock_get.assert_not_called()

    def test_genomes_file_on_a_private_address_is_not_fetched(self):
        responses = [
            _response(STANDARD_HUB_WITH_PRIVATE_GENOMES),
            _response("genome mm10\ntrackDb mm10/trackDb.txt\n"),
            _response(ONE_FILE_HUB.split("\n\n", 1)[1]),  # the track stanza, as a trackDb.txt
        ]
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", side_effect=responses) as mock_get:
            with pytest.raises(HubValidationError, match="public"):
                load_hub("https://example.com/hub.txt", assembly="mm10")
        assert [call.args[0] for call in mock_get.call_args_list] == ["https://example.com/hub.txt"]

    def test_redirect_to_a_private_address_is_not_followed(self):
        redirect = _response(status=302, location="http://internal.example/hub.txt")
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", side_effect=[redirect, _response(ONE_FILE_HUB)]) as mock_get:
            with pytest.raises(HubValidationError, match="public"):
                load_hub("https://example.com/hub.txt")
        assert [call.args[0] for call in mock_get.call_args_list] == ["https://example.com/hub.txt"]

    def test_redirect_to_a_public_address_is_followed(self):
        redirect = _response(status=301, location="/moved/hub.txt")
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", side_effect=[redirect, _response(ONE_FILE_HUB)]) as mock_get:
            stanzas = load_hub("https://example.com/hub.txt")
        assert [stanza["track"] for stanza in stanzas] == ["t1"]
        assert mock_get.call_args_list[1].args[0] == "https://example.com/moved/hub.txt"

    def test_endless_redirects_give_up(self):
        loop = _response(status=302, location="https://example.com/hub.txt")
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", return_value=loop) as mock_get:
            with pytest.raises(HubValidationError, match="redirects"):
                load_hub("https://example.com/hub.txt")
        assert mock_get.call_count == MAX_REDIRECTS + 1

    def test_allow_private_urls_fetches_a_private_hub(self):
        with patch("hub2gos.parser.socket.getaddrinfo", side_effect=_resolve(self.ADDRESSES)), \
             patch("hub2gos.parser.requests.get", return_value=_response(ONE_FILE_HUB)) as mock_get:
            stanzas = load_hub("http://internal.example/hub.txt", allow_private_urls=True)
        assert [stanza["track"] for stanza in stanzas] == ["t1"]
        assert mock_get.call_args.kwargs["timeout"]


class TestJoinPath:

    def test_joins_local_paths(self):
        result = _join_path("/some/dir", "genomes.txt", is_url=False)
        assert result == "/some/dir/genomes.txt"

    def test_joins_url_paths(self):
        result = _join_path("https://example.com/hubs/", "genomes.txt", is_url=True)
        assert result == "https://example.com/hubs/genomes.txt"

    def test_joins_nested_local_path(self):
        result = _join_path("/some/dir", "mm10/trackDb.txt", is_url=False)
        assert result == "/some/dir/mm10/trackDb.txt"

    def test_joins_nested_url_path(self):
        result = _join_path("https://example.com/hubs/", "mm10/trackDb.txt", is_url=True)
        assert result == "https://example.com/hubs/mm10/trackDb.txt"