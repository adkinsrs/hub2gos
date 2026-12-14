__version__ = "0.6.0"

import logging

from .exceptions import Hub2GosError, HubValidationError, TrackUrlError  # noqa: F401
from .options import BuildResult, RenderOptions, SkippedTrack  # noqa: F401
from .build import build_tracks, compile_track_stanzas, zoom_view_to_domain  # noqa: F401
from .parser import (  # noqa: F401
    fetch_trackdb_path,
    load_hub,
    parse_hub_from_file,
    parse_tracks_from_trackdb,
    validate_hub_contents,
    validate_track_contents,
)

# Sets up logging messages to be destroyed on default
# Users can configure logging in their own scripts to see messages from this package
logging.getLogger(__name__).addHandler(logging.NullHandler())