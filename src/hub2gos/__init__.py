__version__ = "0.3.0"

import logging

from .exceptions import Hub2GosError, HubValidationError, TrackUrlError  # noqa: F401

# Sets up logging messages to be destroyed on default
# Users can configure logging in their own scripts to see messages from this package
logging.getLogger(__name__).addHandler(logging.NullHandler())