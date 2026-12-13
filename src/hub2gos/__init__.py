__version__ = "0.5.0"

import logging

from .exceptions import Hub2GosError, HubValidationError, TrackUrlError  # noqa: F401
from .options import BuildResult, RenderOptions, SkippedTrack  # noqa: F401
from .compiler import build_tracks, compile_track_stanzas  # noqa: F401
from .parser import load_hub  # noqa: F401

# Sets up logging messages to be destroyed on default
# Users can configure logging in their own scripts to see messages from this package
logging.getLogger(__name__).addHandler(logging.NullHandler())