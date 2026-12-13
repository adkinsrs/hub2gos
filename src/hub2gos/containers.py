"""
Handles Gosling specialty View configurations (i.e. grouping multiple tracks into a single view).
"""

import logging

import gosling as gos
from .components import TrackSpec, HiCSpec, TRACK_DEFAULT_WIDTH, TRACK_DEFAULT_HEIGHT

logger = logging.getLogger(__name__)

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
    A square view holding one Hi-C track.

    The view is a Gosling overlay with the Hi-C matrix as its only track, so a caller can append
    tracks of its own, such as a highlighted region, to the view's "tracks" list. Find the view
    by its id, "{prefix}view-{ident}".
    """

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
        return gos.overlay(hic_track).properties(
            title=self.title,
            width=self.width,
            height=self.width,
            id=f"{prefix}view-{self.ident}",
        )
