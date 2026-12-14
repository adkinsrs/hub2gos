"""
Deprecated: this module was renamed to hub2gos.build in 0.6.0 and will be removed in a later release.

Import from hub2gos.build, or from the hub2gos package itself, instead.
"""

import warnings

from .build import *  # noqa: F401,F403

warnings.warn(
    "hub2gos.compiler is deprecated and will be removed in a later release; import from hub2gos.build instead.",
    DeprecationWarning,
    stacklevel=2,
)
