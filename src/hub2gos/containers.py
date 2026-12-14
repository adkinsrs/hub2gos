"""
Deprecated: this module was renamed to hub2gos.views in 0.6.0 and will be removed in a later release.

Import from hub2gos.views, or from the hub2gos package itself, instead.
"""

import warnings

from .views import *  # noqa: F401,F403

warnings.warn(
    "hub2gos.containers is deprecated and will be removed in a later release; import from hub2gos.views instead.",
    DeprecationWarning,
    stacklevel=2,
)
