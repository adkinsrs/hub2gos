"""
Track templates: one TrackSpec subclass per UCSC track type, and the track defaults.

The view templates that draw several tracks as one view are in views.py.
"""

import logging
from abc import ABC, abstractmethod
from urllib.parse import urlparse

import gosling as gos

from .exceptions import TrackUrlError

logger = logging.getLogger(__name__)

#: Default width of every track and view, in pixels.
TRACK_DEFAULT_WIDTH = 1180
#: Default base height of a track, in pixels, before the visibility factor.
TRACK_DEFAULT_HEIGHT = 50

#: Track height is the base height times this factor for the track's visibility. Visibilities that
#: aren't listed (e.g. UCSC's "pack" or "squish") use 1.0. "hide" always leaves the track out.
DEFAULT_VISIBILITY_SCALE = {"dense": 1.0, "full": 1.5}

#: UCSC visibility values.
VALID_VISIBILITIES = ("hide", "dense", "squish", "pack", "full")
#: Visibility of a stanza with no ``visibility`` field.
DEFAULT_STANZA_VISIBILITY = "dense"

#: Color scales HiGlass accepts for matrix tracks (others will not render).
HIC_COLORSCALES = ("viridis", "grey", "warm", "spectral", "cividis", "bupu", "rdbu", "hot", "pink")
#: Color scale for Hi-C tracks when none is chosen and colorblind mode is off.
DEFAULT_HIC_COLORSCALE = "bupu"

#: Where the genomic x-axis is drawn on each track. "none" suits stacked tracks that share one axis.
VALID_X_AXES = ("none", "top", "bottom")
#: Default x-axis placement.
DEFAULT_X_AXIS = "none"

#: What to do when a data URL fails the check in TrackSpec.check_url():
#: "skip" logs a warning and leaves the track out, "error" raises TrackUrlError.
VALID_URL_CHECKS = ("skip", "error")
#: Default URL check mode.
DEFAULT_URL_CHECK = "skip"

#: Values of a gos_* hub field that count as "on".
TRUTHY_VALUES = ("true", "yes", "1", "on")


def is_truthy(value) -> bool:
    """Interpret a hub field value such as "true", "yes" or "1" as a boolean."""
    return str(value).strip().lower() in TRUTHY_VALUES


class TrackSpec(ABC):
    """
    Abstract base class for Gosling Track specifications. Subclasses should implement the get_encoding method to define how the track is rendered.
    """

    # File extensions the data URL may end with (case-insensitive). Empty means only the scheme is checked.
    URL_EXTENSIONS: tuple[str, ...] = ()

    def __init__(self, data_url, color="steelblue", title="", ident="", visibility="full",
                 x_axis=DEFAULT_X_AXIS, url_check=DEFAULT_URL_CHECK, gos_options=None,
                 width=TRACK_DEFAULT_WIDTH, height=TRACK_DEFAULT_HEIGHT, visibility_scale=None):
        """
        Initializes a TrackSpec instance.

        Args:
            data_url (str): The URL to the data file (e.g., BigWig, BED, etc.).
            color (str): The color to use for the track. Defaults to "steelblue".
            title (str): The title of the track. Defaults to an empty string.
            ident (str): An identifier for the track. Defaults to the title if not provided.
            visibility (str): The visibility of the track ("full", "dense", "hide").
            x_axis (str): Where to draw the genomic x-axis: "none" (default), "top" or "bottom".
            url_check (str): What to do when the data URL fails check_url(): "skip" (default) logs and
                skips the track, "error" raises TrackUrlError.
            gos_options (dict): The track's "gos_*" hub fields, keyed by their full name (e.g. "gos_flip").
            width (int): The track width in pixels. Defaults to TRACK_DEFAULT_WIDTH.
            height (int): The base track height in pixels, before the visibility factor. Defaults to TRACK_DEFAULT_HEIGHT.
            visibility_scale (dict): Visibility -> height factor. Defaults to DEFAULT_VISIBILITY_SCALE.

        Raises:
            ValueError: If x_axis or url_check is not one of the allowed values.
        """
        if x_axis not in VALID_X_AXES:
            raise ValueError(f"x_axis must be one of {', '.join(VALID_X_AXES)}; got '{x_axis}'.")
        if url_check not in VALID_URL_CHECKS:
            raise ValueError(f"url_check must be one of {', '.join(VALID_URL_CHECKS)}; got '{url_check}'.")

        self.data_url = data_url
        self.color = color
        self.width = width
        self.height = height
        self.title = title
        self.ident = ident or title
        self.visibility = visibility
        self.x_axis = x_axis
        self.url_check = url_check
        self.gos_options = dict(gos_options or {})

        scale = DEFAULT_VISIBILITY_SCALE if visibility_scale is None else visibility_scale
        if self.visibility == "hide":
            self.height = 0
        else:
            self.height *= scale.get(self.visibility, 1.0)

    def url_problem(self) -> str | None:
        """
        Return why the data URL can't be streamed by Gosling, or None if it looks fine.

        Only the URL text is checked; nothing is fetched. The reason is a clause such as
        "its data URL '...' must end with one of: .bw, .bigwig", for use in a sentence.
        """
        if not self.data_url:
            return "it has no data URL (set bigDataUrl or gos_url)"
        parsed = urlparse(self.data_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return f"its data URL '{self.data_url}' must be an absolute http:// or https:// URL"
        if self.URL_EXTENSIONS and not parsed.path.lower().endswith(self.URL_EXTENSIONS):
            return (
                f"its data URL '{self.data_url}' must end with one of: {', '.join(self.URL_EXTENSIONS)}"
                " (for file types Gosling can't read directly, point gos_url at a converted file)"
            )
        return None

    def check_url(self) -> bool:
        """
        Check that Gosling can stream the data URL: an http(s) URL whose path ends with an expected extension.

        Only the URL text is checked; nothing is fetched.

        Returns:
            bool: True if the URL passes. False if it fails and url_check is "skip" (a warning is logged).

        Raises:
            TrackUrlError: If the URL fails and url_check is "error".
        """
        problem = self.url_problem()
        if problem is None:
            return True
        if self.url_check == "error":
            raise TrackUrlError(f"Track '{self.ident}' can't be drawn because {problem}.")
        logger.warning(f"Track '{self.ident}' was skipped because {problem}.")
        return False

    @abstractmethod
    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Abstract method to be implemented by subclasses to return the Gosling encoding for the track.

        This builds the encoding only. It does not check visibility or the data URL; render() does.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str): A prefix to be added to the track ID.
            is_child (bool): Whether the track is a child track in a composite view.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        pass

    def render(self, prefix=""):
        """
        Renders the track encoding if the track is visible and its data URL passes check_url().

        Args:
            prefix (str): A prefix to be added to the track ID.

        Returns:
            gos.Track or None: The Gosling Track object, or None if the track is hidden or its URL failed the check.

        Raises:
            TrackUrlError: If the URL fails the check and url_check is "error".
        """
        if self.visibility == "hide":
            logger.info(f"Track '{self.ident}' is hidden (visibility hide) and was left out.")
            return None
        if not self.check_url():
            return None
        return self.get_encoding(self.width, self.height, prefix=prefix, is_child=False)

class BigWigSpec(TrackSpec):
    """
    Represents a Gosling Track specification for BigWig files.
    """

    URL_EXTENSIONS = (".bw", ".bigwig")

    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Gets the Gosling encoding for the BigWig track.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str, optional): A prefix to be added to the track ID. Defaults to "".
            is_child (bool, optional): Whether the track is a child track in a composite view. Defaults to False.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        bigwig_data = gos.BigWigData(type="bigwig", url=self.data_url)
        track = (
            gos.Track(data=bigwig_data)
            .mark_area()
            .encode(
                color=gos.Color(value=self.color),
                tooltip=[
                    gos.Tooltip(field="position", type="genomic", alt="Position"),
                    gos.Tooltip(field="value", type="quantitative", alt="Peak value", format=".2"),
                ],
                x=gos.X(field="start", type="genomic", axis=self.x_axis),
                xe=gos.X(field="end", type="genomic"),
                y=gos.Y(field="value", type="quantitative", axis="right", aggregate="count"),
            )
            .properties(
                width=width,
                id=f"{prefix}track-{self.ident}",
            )
        )
        if not is_child:
            track = track.properties(height=height, title=self.title)
        return track

class BedSpec(TrackSpec):
    """
    Represents a Gosling Track specification for BED files.
    Since BigBed files are not directly supported in Gosling, this method uses a gzipped BED file for visualization.
    An index file is required for this track type and is assumed to be located at the same URL with a BGZF-formatted .tbi extension.
    """

    URL_EXTENSIONS = (".bed.gz",)

    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Gets the Gosling encoding for the BigBed track.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str, optional): A prefix to be added to the track ID. Defaults to "".
            is_child (bool, optional): Whether the track is a child track in a composite view. Defaults to False.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        bed_data = gos.BedData(type="bed", url=self.data_url, indexUrl=f"{self.data_url}.tbi")
        track = (
            gos.Track(data=bed_data)
            .mark_rect()
            .encode(
                x=gos.X(field="start", type="genomic", axis=self.x_axis),
                xe=gos.X(field="end", type="genomic"),
                size=gos.Size(value=10),
                color=gos.Color(value=self.color),
            ).properties(
                width=width,
                id=f"{prefix}track-{self.ident}",
            )
        )
        if not is_child:
            track = track.properties(height=height, title=self.title)
        return track

class BigInteractSpec(TrackSpec):
    """
    Represents a Gosling Track specification for BigInteract (chromatin interaction) files.
    This class is designed to handle BigInteract data visualization using a BEDDB-formatted file, which is typically stored on a HiGlass server.

    Arcs are drawn in the track color. Set "gos_flip on" in the stanza to draw them downward.

    The tileset must be built from a BED file whose first columns are chromosome, start, end and,
    optionally, strand. Each row is drawn as one arc from start to end. Strand is read but not used.
    """

    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Gets the Gosling encoding for the BigInteract track.
        Since BigInteract files are only compatible with UCSC, this method uses a BEDDB-formatted file for visualization.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str, optional): A prefix to be added to the track ID. Defaults to "".
            is_child (bool, optional): Whether the track is a child track in a composite view. Defaults to False.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        biginteract_data = gos.BeddbData(
            type="beddb",
            url=self.data_url,
            genomicFields=[
                {"index": 1, "name": "start"},
                {"index": 2, "name": "end"}
            ],
            valueFields=[
                {"index": 0, "name": "chr", "type": "nominal"},
                {"index": 3, "name": "strand", "type": "nominal"},
            ],
        )
        # "gos_flip on" in the hub draws the arcs downward, e.g. to tell two strands apart.
        flip = is_truthy(self.gos_options.get("gos_flip", ""))
        track = (
            gos.Track(data=biginteract_data)
            .mark_withinLink()
            .encode(
                x=gos.X(field="start", type="genomic", axis=self.x_axis),
                xe=gos.X(field="end", type="genomic"),
                y=gos.Y(flip=flip),
                stroke=gos.Stroke(value=self.color),
                strokeWidth=gos.StrokeWidth(value=1),
            ).properties(
                width=width,
                id=f"{prefix}track-{self.ident}",
            )
        )
        if not is_child:
            track = track.properties(height=height, title=self.title)
        return track

class HiCSpec(TrackSpec):
    """
    Represents a Gosling Track specification for HiC (chromatin interaction) files.
    This class is designed to handle HiC data visualization using a cooler-formatted file, which is typically stored on a HiGlass server.

    The matrix is colored by contact value with a HiGlass color scale (see HIC_COLORSCALES) rather than the track color.
    """

    def __init__(self, *args, colorscale=DEFAULT_HIC_COLORSCALE, **kwargs):
        """
        Args:
            colorscale (str): The HiGlass color scale for contact values. Defaults to "bupu".
            *args, **kwargs: Passed to TrackSpec.

        Raises:
            ValueError: If colorscale is not one of HIC_COLORSCALES.
        """
        super().__init__(*args, **kwargs)
        if colorscale not in HIC_COLORSCALES:
            raise ValueError(f"colorscale must be one of {', '.join(HIC_COLORSCALES)}; got '{colorscale}'.")
        self.colorscale = colorscale

    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Gets the Gosling encoding for the HiC track.
        Since HiC files are only compatible with UCSC, this method uses a cooler-formatted file for visualization.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str, optional): A prefix to be added to the track ID. Defaults to "".
            is_child (bool, optional): Whether the track is a child track in a composite view. Defaults to False.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        url = self.data_url
        hic_data = gos.MatrixData(type="matrix", url=url)

        hic_track = (
            gos.Track(
                data=hic_data,  # pyright: ignore[reportArgumentType]
            )
            .mark_bar()
            .encode(
                x=gos.X(field="xs", type="genomic", axis=self.x_axis),  # pyright: ignore[reportArgumentType]
                xe=gos.Xe(field="xe", type="genomic", axis="none"),  # pyright: ignore[reportArgumentType]
                y=gos.Y(field="ys", type="genomic", axis="none"),  # pyright: ignore[reportArgumentType]
                ye=gos.Ye(field="ye", type="genomic", axis="none"),  # pyright: ignore[reportArgumentType]
                color=gos.Color(field="value", type="quantitative", range=self.colorscale, legend=True),  # pyright: ignore[reportArgumentType]
                style=gos.Style(matrixExtent="full"), # pyright: ignore[reportArgumentType]
            ).properties(
                width=width,
                height=width,   # Keep square aspect ratio
                id=f"{prefix}track-{self.ident}",  # Use the file name without extension as the ID
            )
        )

        if not is_child:
            hic_track = hic_track.properties(
                height=width,
                title=self.title
                )

        return hic_track

# Work in Progress
class BamSpec(TrackSpec):
    """
    This class is a work in progress and may not be fully functional.

    Represents a Gosling Track specification for BAM (Binary Alignment/Map) files.
    An index file is required for this track type and is assumed to be located at the same URL with a .bai extension.
    """

    URL_EXTENSIONS = (".bam",)

    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Gets the Gosling encoding for the Bam track.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str, optional): A prefix to be added to the track ID. Defaults to "".
            is_child (bool, optional): Whether the track is a child track in a composite view. Defaults to False.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        bam_data = gos.BamData(type="bam", url=self.data_url, indexUrl=f"{self.data_url}.bai")
        track = (
            gos.Track(data=bam_data)
            .mark_area()
            .encode(
                color=gos.Color(value=self.color),
                tooltip=[
                    gos.Tooltip(field="position", type="genomic", alt="Position"),
                    gos.Tooltip(field="value", type="quantitative", alt="Peak value", format=".2"),
                ],
                x=gos.X(field="start", type="genomic", axis=self.x_axis),
                xe=gos.X(field="end", type="genomic"),
                y=gos.Y(field="value", type="quantitative", axis="right", aggregate="count"),
            )
            .properties(
                width=width,
                id=f"{prefix}track-{self.ident}",
            )
        )
        if not is_child:
            track = track.properties(height=height, title=self.title)
        return track

# Work in Progress
class VcfSpec(TrackSpec):
    """
    This class is a work in progress and may not be fully functional.

    Represents a Gosling Track specification for VCF (Variant Call Format) files, drawn as one row of points
    at each variant's position. The file must be gzipped
    An index file is required for this track type and is assumed to be located at the same URL with a BGZF-formatted .tbi extension.
    """

    URL_EXTENSIONS = (".vcf.gz",)

    def get_encoding(self, width, height, prefix="", is_child=False):
        """
        Gets the Gosling encoding for the VCF track.

        Args:
            width (int): The width of the track.
            height (int): The height of the track.
            prefix (str, optional): A prefix to be added to the track ID. Defaults to "".
            is_child (bool, optional): Whether the track is a child track in a composite view. Defaults to False.

        Returns:
            gos.Track: A Gosling Track object representing the track encoding.
        """
        vcf_data = gos.VcfData(type="vcf", url=self.data_url, indexUrl=f"{self.data_url}.tbi")
        # Gosling's VCF data source gives each variant a "POS" (plus "REF", "ALT", "MUTTYPE", ...);
        # it has no "start", "end" or "value" fields. Variants are drawn as a row of points.
        track = (
            gos.Track(data=vcf_data)
            .mark_point()
            .encode(
                color=gos.Color(value=self.color),
                tooltip=[
                    gos.Tooltip(field="POS", type="genomic", alt="Position"),
                    gos.Tooltip(field="REF", type="nominal", alt="Reference"),
                    gos.Tooltip(field="ALT", type="nominal", alt="Alternate"),
                    gos.Tooltip(field="MUTTYPE", type="nominal", alt="Mutation type"),
                ],
                x=gos.X(field="POS", type="genomic", axis=self.x_axis),
            )
            .properties(
                width=width,
                id=f"{prefix}track-{self.ident}",
            )
        )
        if not is_child:
            track = track.properties(height=height, title=self.title)
        return track