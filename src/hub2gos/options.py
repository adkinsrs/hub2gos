"""
Options for turning track stanzas into Gosling tracks, and the result of doing so.

RenderOptions is what a caller (the CLI, or an application such as gEAR) passes to
compiler.build_tracks(). BuildResult is what comes back: the rendered tracks, plus a
SkippedTrack entry for every track that could not be drawn.
"""

from dataclasses import asdict, dataclass, field

from .components import DEFAULT_URL_CHECK, DEFAULT_X_AXIS, VALID_URL_CHECKS, VALID_X_AXES

# Reason codes for SkippedTrack.reason. Callers can use them to decide what to show users.
SKIP_URL_CHECK = "url_check"                # the data URL can't be streamed by Gosling; the hub author should fix it
SKIP_UNSUPPORTED_TYPE = "unsupported_type"  # hub2gos has no builder for the track type
SKIP_EMPTY_CONTAINER = "empty_container"    # a multiWig container with no tracks that could be drawn


@dataclass(frozen=True)
class RenderOptions:
    """
    How build_tracks() and compile_track_stanzas() draw tracks.

    Attributes:
        x_axis (str): Where each track draws its genomic x-axis: "none" (default), "top" or "bottom".
        url_check (str): What to do when a track's data URL can't be streamed by Gosling:
            "skip" (default) logs a warning, leaves the track out and reports it in BuildResult.skipped;
            "error" raises TrackUrlError.
        colorblind (bool): Replace the hub's track colors with COLORBLIND_PALETTE (in hub order) and draw
            Hi-C tracks with the "cividis" color scale.
        palette (tuple[str, ...] | None): Colors to use instead of the hub's, assigned in hub order and repeated
            if there are more tracks than colors. Takes precedence over colorblind's palette.

    Raises:
        ValueError: If x_axis or url_check is not one of the allowed values.
    """

    x_axis: str = DEFAULT_X_AXIS
    url_check: str = DEFAULT_URL_CHECK
    colorblind: bool = False
    palette: tuple[str, ...] | None = None

    def __post_init__(self):
        if self.x_axis not in VALID_X_AXES:
            raise ValueError(f"x_axis must be one of {', '.join(VALID_X_AXES)}; got '{self.x_axis}'.")
        if self.url_check not in VALID_URL_CHECKS:
            raise ValueError(f"url_check must be one of {', '.join(VALID_URL_CHECKS)}; got '{self.url_check}'.")
        # Store the palette as a tuple so the options stay immutable even if a list was passed.
        if self.palette is not None:
            object.__setattr__(self, "palette", tuple(self.palette))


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
