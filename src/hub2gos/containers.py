"""
View templates: ViewSpec subclasses that draw one or more tracks as a single Gosling view.

These are the view counterpart to the TrackSpec classes in components.py. MultiWigSpec overlays
the bigWig members of a UCSC multiWig container, and HiCViewSpec wraps one Hi-C track in a square
view with an optional highlight. build_tracks() in compiler.py decides which template a stanza
needs, because the choice depends on more than one stanza (a container and its members) or on a
track type. Add a new view template here, and the rule that picks it in build_tracks().
"""

import logging

import gosling as gos
from .components import TrackSpec, HiCSpec, TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT
from .utils import check_region

logger = logging.getLogger(__name__)

# How HiCViewSpec draws a highlighted region: a translucent box with a solid outline.
#: Fill and outline color of the Hi-C highlight box.
HIC_HIGHLIGHT_COLOR = "yellow"
#: Opacity of the Hi-C highlight box's fill.
HIC_HIGHLIGHT_OPACITY = 0.2
#: Width of the Hi-C highlight box's outline, in pixels.
HIC_HIGHLIGHT_STROKE_WIDTH = 4

class ViewSpec:
    """
    Represents a Gosling View specification that can contain multiple tracks.
    """

    def __init__(self, title="", ident="", visibility="full", width=TRACK_DEFAULT_WIDTH, height=TRACK_DEFAULT_HEIGHT):
        """
        Initializes a ViewSpec instance.

        Args:
            title (str): The title of the view.
            ident (str): An identifier for the view. If not provided, defaults to the title.
            visibility (str): The visibility state of the view. Can be "full", "hide", or "condensed".
            width (int): The view width in pixels. Defaults to TRACK_DEFAULT_WIDTH.
            height (int): The view height in pixels. Defaults to TRACK_DEFAULT_HEIGHT. A HiCViewSpec ignores it
                and uses the width, so the matrix stays square.
        """
        self.title = title
        self.ident = ident or title
        self.visibility = visibility
        self.width = width
        self.height = height
        self.members = []

    def add_member(self, track: TrackSpec):
        """
        Adds a TrackSpec member to the view.
        """
        self.members.append(track)

class MultiWigSpec(ViewSpec):
    """
    Represents a Gosling View specification that can contain multiple wiggle tracks.
    """

    def render(self, prefix=""):
        """
        Renders the Gosling view specification for the MultiWigSpec.

        Args:
            prefix (str): A prefix to be added to the view's identifier.

        Returns:
            A Gosling overlay object representing the view, or None if the view is hidden
            or none of its members could be drawn.
        """
        if self.visibility == "hide":
            logger.info(f"View '{self.ident}' is hidden (visibility hide) and was left out.")
            return None

        # Members whose data URL fails the check are left out (check_url logs or raises).
        rendered_members = [
            m.get_encoding(width=self.width, height=self.height, prefix=prefix, is_child=True)
            for m in self.members
            if m.check_url()
        ]
        if not rendered_members:
            logger.warning(f"View '{self.ident}' was skipped because none of its tracks could be drawn.")
            return None

        for i in range(1, len(rendered_members)):
            if rendered_members[i] is not None:
                rendered_members[i] = rendered_members[i].properties(
                    y=gos.Y(field="value", type="quantitative", axis="none", aggregate="count")
                )

        return gos.overlay(*rendered_members).properties(
            title=self.title,
            width=self.width,
            height=self.height,
            opacity=gos.Opacity(value=0.5),
            id=f"{prefix}view-{self.ident}"
        )

class HiCViewSpec(ViewSpec):
    """
    A square view holding one Hi-C track, optionally with a highlighted region.

    The view is a Gosling overlay: the Hi-C matrix, then (if a highlight is set) a translucent box
    covering the region on both axes, e.g. around a gene. A caller can also append tracks of its own
    to the view's "tracks" list. Find the view by its id, "{prefix}view-{ident}".
    """

    def __init__(self, *args, highlight=None, **kwargs):
        """
        Args:
            highlight (tuple, optional): (chromosome, start, end) to draw as a box over the matrix.
                None (default) draws no box.
            *args, **kwargs: Passed to ViewSpec.

        Raises:
            ValueError: If highlight is not a valid (chromosome, start, end) region.
        """
        super().__init__(*args, **kwargs)
        self.highlight = None if highlight is None else check_region(highlight, "highlight")

    def _highlight_track(self, prefix=""):
        """Return the box over self.highlight as a Gosling track."""
        chromosome, start, end = self.highlight
        region = gos.JsonData(
            type="json",
            values=[{"chrom": chromosome, "x": start, "xe": end, "y": start, "ye": end}],
            chromosomeField="chrom",
            genomicFields=["x", "xe", "y", "ye"],
        )
        return (
            gos.Track(data=region)
            .mark_bar()
            .encode(
                x=gos.X(field="x", type="genomic", axis="none"),
                xe=gos.Xe(field="xe", type="genomic", axis="none"),
                y=gos.Y(field="y", type="genomic", axis="none"),
                ye=gos.Ye(field="ye", type="genomic", axis="none"),
                color=gos.Color(value=HIC_HIGHLIGHT_COLOR),
                opacity=gos.Opacity(value=HIC_HIGHLIGHT_OPACITY),
                stroke=gos.Stroke(value=HIC_HIGHLIGHT_COLOR),
                strokeWidth=gos.StrokeWidth(value=HIC_HIGHLIGHT_STROKE_WIDTH),
            )
            .properties(id=f"{prefix}highlight-{self.ident}")
        )

    def render(self, prefix=""):
        """
        Renders the Hi-C track as a square overlay view.

        Args:
            prefix (str): A prefix to be added to the view's and the track's identifiers.

        Returns:
            A Gosling overlay object, or None if the view is hidden or the track's URL failed the check.

        Raises:
            ValueError: If the view does not hold exactly one HiCSpec member.
        """
        if len(self.members) != 1 or not isinstance(self.members[0], HiCSpec):
            raise ValueError("HiCViewSpec needs exactly one HiCSpec member.")

        if self.visibility == "hide":
            logger.info(f"View '{self.ident}' is hidden (visibility hide) and was left out.")
            return None

        hic = self.members[0]
        if not hic.check_url():
            return None

        # Width is used for the height too, so the matrix stays square.
        hic_track = hic.get_encoding(width=self.width, height=self.width, prefix=prefix, is_child=True)
        tracks = [hic_track]
        if self.highlight is not None:
            tracks.append(self._highlight_track(prefix))
        return gos.overlay(*tracks).properties(
            title=self.title,
            width=self.width,
            height=self.width,
            id=f"{prefix}view-{self.ident}",
        )
