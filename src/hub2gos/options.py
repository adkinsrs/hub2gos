"""
Options for turning track stanzas into Gosling tracks, and the result of doing so.

RenderOptions is what a caller (the CLI, or an application such as gEAR) passes to
compiler.build_tracks(). BuildResult is what comes back: the rendered tracks, plus a
SkippedTrack entry for every track that could not be drawn.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from types import MappingProxyType

from .components import (
    DEFAULT_STANZA_VISIBILITY,
    DEFAULT_URL_CHECK,
    DEFAULT_VISIBILITY_SCALE,
    DEFAULT_X_AXIS,
    HIC_COLORSCALES,
    TRACK_DEFAULT_HEIGHT,
    TRACK_DEFAULT_WIDTH,
    VALID_URL_CHECKS,
    VALID_VISIBILITIES,
    VALID_X_AXES,
    TrackSpec,
)
from .utils import check_region

# Reason codes for SkippedTrack.reason. Callers can use them to decide what to show users.
SKIP_URL_CHECK = "url_check"                #: The data URL can't be streamed by Gosling; the hub author should fix it.
SKIP_REFUSED_TYPE = "refused_type"          #: The caller refused the track type (RenderOptions.refuse).
SKIP_UNSUPPORTED_TYPE = "unsupported_type"  #: hub2gos has no builder for the track type.
SKIP_EMPTY_CONTAINER = "empty_container"    #: A multiWig container with no tracks that could be drawn.


@dataclass(frozen=True)
class RenderOptions:
    """
    How build_tracks() and compile_track_stanzas() draw tracks.

    Attributes:
        width (int): Width of every track and view, in pixels. Hi-C views are width x width.
        height (int): Base height of a track, in pixels, before the visibility factor. Also the MultiWig view height.
        prefix (str): Prepended to every track and view id (e.g. "left-" gives "left-track-<name>"), so the
            same hub can be drawn twice in one spec.
        visibility_scale (Mapping[str, float]): Visibility -> height factor for tracks (default: dense 1.0,
            full 1.5). Unlisted visibilities use 1.0. "hide" can't be listed; hidden tracks are always left out.
        scale_multiwig_height (bool): Also apply visibility_scale to multiWig views, so a "full" container is
            taller than a "dense" one. Defaults to False: multiWig views use the base height.
        default_visibility (str): Visibility for a stanza with no "visibility" field (one of
            VALID_VISIBILITIES). Defaults to "dense".
        hic_colorscale (str | None): HiGlass color scale for Hi-C tracks (see HIC_COLORSCALES). None uses
            "cividis" in colorblind mode and "bupu" otherwise.
        hic_highlight (tuple[str, int, int] | None): (chromosome, start, end) to draw as a translucent yellow
            box over every Hi-C matrix, e.g. the gene being viewed. None (default) draws no box.
        x_axis (str): Where each track draws its genomic x-axis: "none" (default), "top" or "bottom".
        url_check (str): What to do when a track's data URL can't be streamed by Gosling:
            "skip" (default) logs a warning, leaves the track out and reports it in BuildResult.skipped;
            "error" raises TrackUrlError.
        colorblind (bool): Replace the hub's track colors with COLORBLIND_PALETTE (in hub order) and draw
            Hi-C tracks with the "cividis" color scale.
        palette (tuple[str, ...] | None): Colors to use instead of the hub's, assigned in hub order and repeated
            if there are more tracks than colors. Takes precedence over colorblind's palette.
            Each stanza of a supported, non-refused type other than Hi-C takes the next color, even if it is
            hidden or fails the URL check. Hi-C, refused and unsupported tracks take none. So the colors depend
            only on the stanzas and this rule, not on width, height or prefix, and two panels drawn from the
            same hub get the same colors.
        builders (Mapping[str, type[TrackSpec]]): Track type -> TrackSpec subclass to use instead of the built-in
            one, e.g. {"vcfTabix": MyVcfSpec}. Merged over factory.TRACK_TYPE_MAP, so it can also add a type.
            A builder takes the same constructor arguments as TrackSpec.
        refuse (Mapping[str, str]): Track type -> reason. Tracks of these types are left out and reported in
            BuildResult.skipped with reason "refused_type", e.g. {"bam": "BAM tracks are too resource-intensive."}.
            Refusal wins over builders.

    Raises:
        ValueError: If a value is out of range or not one of the allowed values, or a builder is not a
            TrackSpec subclass.
    """

    width: int = TRACK_DEFAULT_WIDTH
    height: int = TRACK_DEFAULT_HEIGHT
    prefix: str = ""
    visibility_scale: Mapping[str, float] = field(default_factory=lambda: dict(DEFAULT_VISIBILITY_SCALE))
    scale_multiwig_height: bool = False
    default_visibility: str = DEFAULT_STANZA_VISIBILITY
    hic_colorscale: str | None = None
    hic_highlight: tuple[str, int, int] | None = None
    x_axis: str = DEFAULT_X_AXIS
    url_check: str = DEFAULT_URL_CHECK
    colorblind: bool = False
    palette: tuple[str, ...] | None = None
    builders: Mapping[str, type[TrackSpec]] = field(default_factory=dict)
    refuse: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if self.width <= 0 or self.height <= 0:
            raise ValueError(f"width and height must be positive; got {self.width} x {self.height}.")
        if "hide" in self.visibility_scale:
            raise ValueError("visibility_scale can't set 'hide'; hidden tracks are always left out.")
        if any(factor < 0 for factor in self.visibility_scale.values()):
            raise ValueError("visibility_scale factors must not be negative.")
        if self.default_visibility not in VALID_VISIBILITIES:
            raise ValueError(
                f"default_visibility must be one of {', '.join(VALID_VISIBILITIES)}; got '{self.default_visibility}'."
            )
        if self.hic_colorscale is not None and self.hic_colorscale not in HIC_COLORSCALES:
            raise ValueError(
                f"hic_colorscale must be one of {', '.join(HIC_COLORSCALES)}; got '{self.hic_colorscale}'."
            )
        if self.hic_highlight is not None:
            object.__setattr__(self, "hic_highlight", check_region(self.hic_highlight, "hic_highlight"))
        if self.x_axis not in VALID_X_AXES:
            raise ValueError(f"x_axis must be one of {', '.join(VALID_X_AXES)}; got '{self.x_axis}'.")
        if self.url_check not in VALID_URL_CHECKS:
            raise ValueError(f"url_check must be one of {', '.join(VALID_URL_CHECKS)}; got '{self.url_check}'.")
        # Store the palette as a tuple so the options stay immutable even if a list was passed.
        if self.palette is not None:
            object.__setattr__(self, "palette", tuple(self.palette))
        for track_type, builder in self.builders.items():
            if not (isinstance(builder, type) and issubclass(builder, TrackSpec)):
                hint = " To leave a track type out, use refuse instead." if builder is None else ""
                raise ValueError(f"builders['{track_type}'] must be a TrackSpec subclass; got {builder!r}.{hint}")
        # Read-only copies, so changing the caller's dicts later doesn't change these options.
        object.__setattr__(self, "visibility_scale", MappingProxyType(dict(self.visibility_scale)))
        object.__setattr__(self, "builders", MappingProxyType(dict(self.builders)))
        object.__setattr__(self, "refuse", MappingProxyType(dict(self.refuse)))


@dataclass(frozen=True)
class SkippedTrack:
    """
    A track that build_tracks() left out, and why.

    Tracks hidden with "visibility hide" are left out on purpose and are not reported.

    Attributes:
        track (str | None): The stanza's "track" name.
        label (str | None): The stanza's "shortLabel".
        type (str | None): The stanza's "type".
        reason (str): One of the SKIP_* codes in this module.
        message (str): A sentence for the hub's author saying what was skipped and why.
        parent (str | None): The multiWig container the track belongs to, if any.
    """

    track: str | None
    label: str | None
    type: str | None
    reason: str
    message: str
    parent: str | None = None

    def to_dict(self) -> dict:
        """Return the entry as a plain dict, e.g. to send in a JSON response."""
        return asdict(self)


@dataclass
class BuildResult:
    """
    What build_tracks() returns.

    Attributes:
        tracks (list): Rendered Gosling tracks and views (gos.Track or gos.View), in hub order.
        skipped (list[SkippedTrack]): Tracks that were left out, in the order they were found.
        hic_found (bool): True if at least one Hi-C track was drawn.
    """

    tracks: list = field(default_factory=list)
    skipped: list[SkippedTrack] = field(default_factory=list)
    hic_found: bool = False
