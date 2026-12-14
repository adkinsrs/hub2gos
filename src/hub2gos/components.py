"""
Deprecated: this module was renamed to hub2gos.tracks in 0.6.0 and will be removed in a later release.

Import from hub2gos.tracks, or from the hub2gos package itself, instead.
"""

import warnings

from .tracks import *  # noqa: F401,F403

warnings.warn(
    "hub2gos.components is deprecated and will be removed in a later release; import from hub2gos.tracks instead.",
    DeprecationWarning,
    stacklevel=2,
)
