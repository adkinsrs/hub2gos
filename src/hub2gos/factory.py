"""
Deprecated: this module was renamed to hub2gos.track_factory in 0.6.0 and will be removed in a later release.

Import from hub2gos.track_factory, or from the hub2gos package itself, instead.
"""

import warnings

from .track_factory import *  # noqa: F401,F403

warnings.warn(
    "hub2gos.factory is deprecated and will be removed in a later release; import from hub2gos.track_factory instead.",
    DeprecationWarning,
    stacklevel=2,
)
