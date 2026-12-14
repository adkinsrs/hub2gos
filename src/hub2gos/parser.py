"""
Parse a UCSC Trackhub file and return a list of track stanzas as dictionaries.

Can accept UCSC useOneFile mode trackhub files or the more common multi-file trackhub format.
"""

import ipaddress
import logging
import os
import requests
import socket

from pathlib import Path
from urllib.parse import urljoin, urlparse

from .exceptions import HubValidationError
from .track_factory import TRACK_TYPE_MAP

logger = logging.getLogger(__name__)

# TODO: Move to a constants file since this has common stuff to the factory module.
VALID_TYPES = ["bam", "bigWig", "bigBed", "bigInteract", "hic", "vcfTabix"]
VALID_CONTAINER_TYPES = ["multiWig"]

#: Seconds to wait for a remote hub file before giving up.
FETCH_TIMEOUT = 10
#: Most redirects followed when fetching a remote hub file.
MAX_REDIRECTS = 5

# These are the fields that we will use for Gosling, though other fields will be preserved for compatibility with the UCSC Genome Browser.
# These are valid UCSC fields and will not include custom fields for Gosling (marked with "gos_").
HUB_FIELDS = ["hub", "shortLabel", "longLabel", "email", "useOneFile", "genome", "genomesFile"]
TRACK_FIELDS = ["track", "name", "type", "bigDataUrl", "shortLabel", "longLabel", "visibility", "color", "autoScale", "container", "parent"]

def _is_safe_public_http_url(url: str, allow_private_urls: bool = False) -> bool:
    """
    Return True if URL is HTTP(S) and resolves only to public IP addresses.

    With allow_private_urls, any http(s) URL passes, e.g. a hub on a local development server.
    """
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False

        if allow_private_urls:
            return True

        host = parsed.hostname
        addrinfo = socket.getaddrinfo(host, None)

        for info in addrinfo:
            ip_str = info[4][0]
            ip_obj = ipaddress.ip_address(ip_str)
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_multicast
                or ip_obj.is_reserved
                or ip_obj.is_unspecified
            ):
                return False

        return True
    except Exception:
        return False


def _normalize_track_dict(track: dict, resolve_urls: bool = False, trackdb_url: str = "",
                          allow_private_urls: bool = False) -> dict:
    """
    Normalize a track dictionary to consistent field names and formats.

    Args:
        track (dict): Raw track dictionary from parsing.
        resolve_urls (bool): Whether to resolve relative URLs (for trackDb parsing).
        trackdb_url (str): Base URL for resolving relative URLs.

    Returns:
        dict: Normalized track dictionary with consistent keys.
    """
    normalized = {}

    # Copy standard fields
    for key in TRACK_FIELDS:
        if key in track:
            normalized[key] = track[key]

    # Copy Gosling fields
    for key in track:
        if key.startswith("gos_"):
            normalized[key] = track[key]

    if "track" not in normalized:
        raise HubValidationError(
            f"One of the track stanzas in your hub is missing the required 'track' field: {track}. "
            "Please add a track name and try again."
        )

    # Normalize color format to rgb()
    if "color" in normalized and not normalized["color"].startswith("rgb("):
        normalized["color"] = f"rgb({normalized['color']})"

    # Container tracks don't have bigDataUrl, so we can return early
    if "container" in normalized and normalized["container"] in VALID_CONTAINER_TYPES:
        return normalized

    # Handle bigDataUrl with optional URL resolution
    if "bigDataUrl" in track:
        url = track["bigDataUrl"]
        if resolve_urls:
            # Resolve relative URLs
            if not url.startswith("http://") and not url.startswith("https://"):
                url = urljoin(trackdb_url, url)
            # Follow redirects to the file's final URL, checking each address before it is requested.
            # Any problem keeps the URL as written: resolving it is a convenience, not a requirement.
            try:
                response, final_url = _request_public_url(requests.head, url, allow_private_urls)
                if response.status_code == 200:
                    url = final_url
            except Exception as e:
                logger.warning(f"Could not resolve URL for track '{normalized.get('track')}': {e}")
        normalized["bigDataUrl"] = url

    return normalized

def _parse_track_stanzas(lines, resolve_urls: bool = False, trackdb_url: str = "",
                         allow_private_urls: bool = False) -> list:
    """
    Internal helper to parse track stanzas from any line-based format.

    Handles the common pattern of parsing "track" blocks with consistent field extraction.
    Used by both trackDb.txt and hub.txt (useOneFile) parsers.

    Args:
        lines (list): Lines to parse (typically from splitlines()).
        resolve_urls (bool): Whether to resolve relative URLs.
        trackdb_url (str): Base URL for URL resolution.

    Returns:
        list: List of normalized track dictionaries.
    """
    track_list = []
    current_track = {}

    for line in lines:
        line = line.strip()

        # Ignore blank lines and comments
        if not line or line.startswith("#"):
            continue

        # Add any Gosling-specific fields to the current track.
        if line.startswith("gos_"):
            if current_track:
                current_track[line.split(" ", 1)[0]] = line.split(" ", 1)[1]
                continue

        # Start of new track stanza
        if line.startswith("track "):
            if current_track:
                track_list.append(_normalize_track_dict(current_track, resolve_urls, trackdb_url, allow_private_urls))
            current_track = {"track": line.split(" ", 1)[1]}

        # Parse track fields (only if we're inside a track stanza)
        elif current_track:
            for field in TRACK_FIELDS:
                if line.startswith(f"{field} "):
                    current_track[field] = line.split(" ", 1)[1]
                    break

    # Don't forget the last track
    if current_track:
        track_list.append(_normalize_track_dict(current_track, resolve_urls, trackdb_url, allow_private_urls))

    return track_list

def _get_parent(path: str, is_url: bool=False) -> str:
    """
    Get the parent directory of a given path or URL.

    Args:
        path (str): Path or URL to get the parent of.
        is_url (bool): Whether the path is a URL.

    Returns:
        str: Parent directory path or URL.
    """
    if is_url:
        parsed = urlparse(path)
        parent_path = os.path.dirname(parsed.path)
        return urljoin(path, parent_path + "/")
    else:
        return str(Path(path).parent)

def _read_contents(path: str, is_url: bool=False, allow_private_urls: bool = False) -> str:
    """
    Read the contents of a file or URL.

    Args:
        path (str): Path to a local file or URL.
        is_url (bool): Whether the path is a URL.
        allow_private_urls (bool): Fetch a URL even if it doesn't resolve to a public address.

    Returns:
        str: Contents of the file or URL.

    Raises:
        FileNotFoundError: If the local file does not exist.
        HubValidationError: If the URL, or a URL it redirects to, doesn't resolve to a public address.
        requests.RequestException: If the URL cannot be fetched.
    """
    if is_url:
        return _fetch_public_url(path, allow_private_urls)
    else:
        if not os.path.isfile(path):
            raise FileNotFoundError(f"File not found: {path}")
        with open(path, "r") as f:
            return f.read()

def _fetch_public_url(url: str, allow_private_urls: bool = False) -> str:
    """Fetch a URL's text, refusing any URL (including a redirect target) that isn't a public http(s) address."""
    response, _ = _request_public_url(requests.get, url, allow_private_urls)
    response.raise_for_status()
    return response.text

def _request_public_url(request, url: str, allow_private_urls: bool = False):
    """
    Make a request (requests.get or requests.head), following redirects one at a time.

    Each URL, including every redirect target, is checked before it is requested, so the request
    never reaches an address that isn't a public http(s) address (unless allow_private_urls).

    Returns:
        tuple: The final (non-redirect) response, and the URL it came from.

    Raises:
        HubValidationError: If a URL isn't public, or there are more than MAX_REDIRECTS redirects.
    """
    for _ in range(MAX_REDIRECTS + 1):
        if not _is_safe_public_http_url(url, allow_private_urls):
            raise HubValidationError(
                f"Refusing to fetch '{url}': it must be an http(s) URL that resolves to a public address."
            )
        response = request(url, timeout=FETCH_TIMEOUT, allow_redirects=False)
        if not response.is_redirect:
            return response, url
        url = urljoin(url, response.headers["Location"])
    raise HubValidationError(f"Gave up fetching '{url}' after {MAX_REDIRECTS} redirects.")

def _join_path(base: str, relative: str, is_url: bool) -> str:
    """
    Join a base path or URL with a relative path.

    Args:
        base (str): Base path or URL.
        relative (str): Relative path to join.
        is_url (bool): Whether the base is a URL.

    Returns:
        str: Joined path or URL.
    """
    if is_url:
        return urljoin(base, relative)
    return str(Path(base) / relative)

def fetch_trackdb_path(genomes_txt: str, assembly: str) -> str:
    """
    Extract the trackDb path for a specified genome assembly from UCSC genomes.txt format.

    Args:
        genomes_txt (str): The contents of a UCSC genomes.txt file as a string.
        assembly (str): The genome assembly identifier to search for (e.g., 'hg38', 'mm10').

    Returns:
        str: The trackDb path for the specified assembly.

    Raises:
        ValueError: If the assembly is not found or trackDb entry is missing.

    Notes:
        Each stanza starts with "genome <assembly>" and ends at a blank line; "trackDb" may be
        on any line of the stanza. The assembly name must match exactly.
    """
    in_stanza = False
    for line in genomes_txt.splitlines():
        fields = line.split(None, 1)
        if not fields:
            in_stanza = False
            continue
        key = fields[0]
        value = fields[1].strip() if len(fields) > 1 else ""
        if key == "genome":
            in_stanza = value == assembly
        elif in_stanza and key == "trackDb" and value:
            return value

    raise ValueError(f"Assembly {assembly} not found in genomes.txt or trackDb entry is missing.")

def load_hub(hub_path: str, assembly: str | None = None, *, allow_private_urls: bool = False) -> list[dict]:
    """
    Orchestrates loading and parsing a UCSC Trackhub from a local or remote source.

    Args:
        hub_path (str): Path or URL to a hub.txt file.
        assembly (str, optional): Genome assembly (required for standard multi-file mode).
        allow_private_urls (bool, optional): Fetch remote hub files, and resolve bigDataUrls, even when
            they don't resolve to a public address (e.g. a local development server). Defaults to False.
            Only turn this on for hub URLs you trust.

    Returns:
        list[dict]: List of parsed track stanza dictionaries ready for compilation.

    Raises:
        HubValidationError: If the hub or its track stanzas fail validation, or a remote hub file's URL
            (or a URL it redirects to) isn't http(s) at a public address.
        ValueError: If assembly is missing in standard mode, or the assembly is not in genomes.txt.
        FileNotFoundError: If required files are not found.
        requests.RequestException: If a remote hub file can't be fetched, including a timeout after FETCH_TIMEOUT seconds.
    """
    # TODO: detect remote vs local and fetch accordingly
    is_url = False
    if hub_path.startswith("http://") or hub_path.startswith("https://"):
        is_url = True

    hub_contents = _read_contents(hub_path, is_url, allow_private_urls)

    hub_json, stanzas = parse_hub_from_file(hub_contents)

    logger.debug(f"Parsed hub.json: {hub_json}")

    validate_hub_contents(hub_json)

    if hub_json.get("useOneFile", "") == "on":
        validate_track_contents(stanzas)
        return stanzas

    # Traditional mode
    hub_dir = _get_parent(hub_path, is_url)

    if not assembly:
        raise ValueError("Assembly genome must be passed in for a standard mode UCSC Trackhub file.")

    # Create the genomes file path based on the hub_dir filepath or url
    genomes_file = _join_path(hub_dir, hub_json.get("genomesFile", "genomes.txt"), is_url)
    logger.debug(f"Looking for genomes.txt at {genomes_file}")

    genomes_contents = _read_contents(genomes_file, is_url, allow_private_urls)
    trackdb_path = fetch_trackdb_path(genomes_contents, assembly)

    trackdb_file = _join_path(hub_dir, trackdb_path, is_url)
    logger.debug(f"Looking for trackDb.txt at {trackdb_file}")

    trackdb_contents = _read_contents(trackdb_file, is_url, allow_private_urls)

    try:
        stanzas = parse_tracks_from_trackdb(trackdb_contents, trackdb_file, allow_private_urls=allow_private_urls)
    except HubValidationError as e:
        raise HubValidationError(f"Failed to parse trackDb from {trackdb_file}: {str(e)}") from e

    validate_track_contents(stanzas)
    return stanzas

def parse_tracks_from_trackdb(trackdb_txt: str, trackdb_url: str, *, allow_private_urls: bool = False) -> list[dict]:
    """
    Parse track stanzas from a UCSC trackDb.txt file.

    Args:
        trackdb_txt (str): The contents of a UCSC trackDb.txt file.
        trackdb_url (str): The base URL of the trackDb.txt file (used to resolve relative URLs).
        allow_private_urls (bool, optional): Resolve bigDataUrls even when they (or a redirect) don't
            resolve to a public address. Defaults to False.

    Returns:
        list: A list of dictionaries, each representing a track with keys like 'track', 'type',
        'bigDataUrl', 'shortLabel', 'longLabel', 'color', 'visibility', etc.

    Example track dict::

        {
            "name": "P1HC_ATAC_1",
            "type": "bigWig",
            "bigDataUrl": "https://example.com/P1HC_ATAC_1.bigwig",
            "shortLabel": "ATAC-seq 1st replicate",
            "longLabel": "ATAC-seq 1st replicate",
            "color": "rgb(31,119,180)",
            "visibility": "dense",
        }
    """
    return _parse_track_stanzas(trackdb_txt.splitlines(), resolve_urls=True, trackdb_url=trackdb_url,
                                allow_private_urls=allow_private_urls)

def parse_hub_from_file(hub_txt: str) -> tuple[dict, list[dict]]:
    """
    Parse hub.txt file in useOneFile mode into hub metadata and track stanzas.

    Args:
        hub_txt (str): The contents of a hub.txt file in useOneFile mode.

    Returns:
        tuple: (hub_dict, track_stanzas_list)
            - hub_dict: Dictionary with hub metadata (hub, shortLabel, longLabel, email, useOneFile, genome)
            - track_stanzas_list: List of track dictionaries

    Notes:
        In useOneFile mode, the hub.txt file contains both hub metadata and track definitions.
        Track stanzas begin with 'track <name>' and are separated by blank lines.
    """
    hub_json = {}
    track_list = []
    lines = hub_txt.splitlines()

    logger.debug(f"Parsing hub.txt with {len(lines)} lines")

    # Parse hub metadata and tracks
    for line in lines:
        line = line.strip()

        # Skip empty lines
        if not line:
            continue

        # Parse hub metadata
        for field in HUB_FIELDS:
            if line.startswith(f"{field} "):
                hub_json[field] = line.split(" ", 1)[1]
                break

        # If it's a track stanza, stop parsing hub metadata
        if line.startswith("track "):
            break

    # Parse track stanzas (rest of the file after hub metadata)
    track_start_idx = next(
        (i for i, l in enumerate(lines) if l.strip().startswith("track ")),  # noqa: E741
        len(lines)
    )
    track_list = _parse_track_stanzas(lines[track_start_idx:], resolve_urls=False, trackdb_url="")

    return hub_json, track_list

def validate_hub_contents(hub_json: dict) -> None:
    """
    Validate the metadata of a UCSC Trackhub hub.txt file.

    Args:
        hub_json (dict): Dictionary containing hub metadata.

    Raises:
        HubValidationError: With a message for the hub's author if validation fails.
    """

    required_hub_fields = ["hub", "shortLabel", "longLabel", "email"]
    exclusive_fields = ["genome", "genomesFile"]
    for field in required_hub_fields:
        if field not in hub_json:
            raise HubValidationError(
                f"Your hub is missing the required '{field}' field. Please add it and try again."
            )
    if not any(field in hub_json for field in exclusive_fields):
        raise HubValidationError(
            "Your hub must have either a 'genome' field (useOneFile mode) or a 'genomesFile' field. "
            "Please add one and try again."
        )

def validate_track_contents(track_stanzas: list, allowed_types=None, check_extensions=None, file_names=None) -> None:
    """
    Validate the contents of track stanzas parsed from a UCSC Trackhub.

    A null "container" or "parent" value is removed from its stanza.

    Args:
        track_stanzas (list): List of dictionaries, each representing a track stanza.
        allowed_types (Iterable[str], optional): Track types to accept. Defaults to VALID_TYPES. An application
            can pass a narrower list to reject a type when a hub is uploaded, e.g. one without "bam".
        check_extensions (Iterable[str], optional): Track types whose data file must end with a file ending
            Gosling can read (the type's TrackSpec.URL_EXTENSIONS, e.g. ".bw" or ".bigwig" for bigWig).
            The file checked is gos_url if set, otherwise bigDataUrl, ignoring any query string. Defaults to
            no check. Leave out types the caller converts before drawing (e.g. bigBed, before gos_url is set).
        file_names (Mapping[str, str], optional): Track name -> file name to check instead of the track's
            URL, for a file that hasn't been uploaded yet.

    Raises:
        HubValidationError: With a message for the hub's author naming the track and the problem.
        ValueError: If check_extensions names a track type that has no list of file endings.
    """

    allowed = list(VALID_TYPES if allowed_types is None else allowed_types)
    accepted_extensions = _accepted_extensions(check_extensions or [])
    file_names = file_names or {}

    for track in track_stanzas:
        required_track_fields = ["track", "type", "shortLabel", "longLabel", "visibility"]
        exclusive_track_fields = ["bigDataUrl", "container"]
        for field in required_track_fields:
            if field not in track:
                if field == "visibility" and "parent" in track:
                    # If the track has a parent, visibility is optional and can be inherited
                    continue
                raise HubValidationError(
                    f"One of your tracks is missing the required '{field}' field: {track}. "
                    "Please add it and try again."
                )
        # Must have one of the exclusive fields (bigDataUrl for data tracks, container for container tracks)
        if not any(field in track for field in exclusive_track_fields):
            raise HubValidationError(
                f"Track '{track['track']}' must have either a 'bigDataUrl' (for a data track) or "
                "a 'container' field (for a grouping track). Please add one and try again."
            )
        if track["type"] not in allowed:
            raise HubValidationError(
                f"Track '{track['track']}' has an unsupported type '{track['type']}'. Supported "
                f"types are: {', '.join(allowed)}. Please correct the track type and try again."
            )

        # Currently we only support container type "multiwig", which is for grouping bigWig tracks.
        if "container" in track:
            # Remove container if it's null to avoid confusion
            if track["container"] is None:
                track.pop("container")
            elif track["container"] not in VALID_CONTAINER_TYPES:
                raise HubValidationError(
                    f"Track '{track['track']}' has an unsupported container type "
                    f"'{track['container']}'. Supported container types are: "
                    f"{', '.join(VALID_CONTAINER_TYPES)}. Please correct it and try again."
                )

        # If "parent" is in track, ensure the referenced parent track exists and is a container
        if "parent" in track:
            parent_name = track["parent"]
            # If parent is null or empty, treat it as no parent
            if parent_name is None:
                track.pop("parent")
            else:
                parent_track = next((t for t in track_stanzas if t.get("track") == parent_name), None)
                if not parent_track:
                    raise HubValidationError(
                        f"Track '{track['track']}' references a parent track '{parent_name}' that "
                        "doesn't exist in this hub. Please check the 'parent' field and try again."
                    )
                if "container" not in parent_track or parent_track["container"] not in VALID_CONTAINER_TYPES:
                    raise HubValidationError(
                        f"Track '{track['track']}' references parent '{parent_name}', but that "
                        "track isn't a valid container track. Please check the 'parent' field and "
                        "try again."
                    )

        if track["type"] in accepted_extensions and "container" not in track:
            _check_file_extension(track, accepted_extensions[track["type"]], file_names)


def _accepted_extensions(track_types) -> dict:
    """Map each track type to the file endings Gosling can read for it (its TrackSpec.URL_EXTENSIONS)."""
    accepted = {}
    for track_type in track_types:
        spec_class = TRACK_TYPE_MAP.get(track_type)
        if spec_class is None or not spec_class.URL_EXTENSIONS:
            raise ValueError(
                f"check_extensions can't check '{track_type}' tracks: hub2gos has no list of file endings for that type."
            )
        accepted[track_type] = spec_class.URL_EXTENSIONS
    return accepted


def _check_file_extension(track: dict, extensions: tuple, file_names) -> None:
    """Raise HubValidationError if the track's data file doesn't end with one of the extensions."""
    uploaded_name = file_names.get(track["track"])
    if uploaded_name:
        file_name, path = uploaded_name, uploaded_name
        fix = "rename the file and upload it again"
    else:
        field = "gos_url" if track.get("gos_url") else "bigDataUrl"
        file_name = track.get(field)
        if not file_name:
            return  # Nothing to check yet; a missing data URL is reported elsewhere.
        path = urlparse(file_name).path  # Leaves out any query string
        fix = f"rename the file or fix {field}"

    if path.lower().endswith(extensions):
        return
    endings = extensions[0] if len(extensions) == 1 else f"{', '.join(extensions[:-1])} or {extensions[-1]}"
    raise HubValidationError(
        f"Track '{track['track']}' ({track['type']}) points to '{file_name}', but Gosling can only read "
        f"{track['type']} files ending in {endings}. Please {fix} and try again."
    )
