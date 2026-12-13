"""
Exceptions raised by hub2gos.

Both exception classes are also ``ValueError`` subclasses, so code that already
catches ``ValueError`` around hub loading keeps working.
"""


class Hub2GosError(Exception):
    """Base class for errors raised by hub2gos."""


class HubValidationError(Hub2GosError, ValueError):
    """A hub.txt or track stanza is missing something hub2gos needs, or has an unsupported value.

    The message is written for the person who wrote the hub, so it can be shown to them directly.
    """


class TrackUrlError(Hub2GosError, ValueError):
    """A track's data URL cannot be streamed by Gosling (not http/https, or the wrong file extension)."""
