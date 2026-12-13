"""
Turns parsed UCSC Trackhub track stanzas into Gosling tracks.

build_tracks() returns the rendered tracks and a report of the ones it left out, for callers that
build their own layout. compile_track_stanzas() wraps the tracks in one vertical Gosling View.
"""

import itertools
import logging

import colorcet
import gosling as gos
from .factory import TrackSpecFactory, TRACK_TYPE_MAP
from .components import HiCSpec, DEFAULT_HIC_COLORSCALE
from .containers import MultiWigSpec, HiCViewSpec
from .exceptions import TrackUrlError
from .options import (
    BuildResult,
    RenderOptions,
    SkippedTrack,
    SKIP_EMPTY_CONTAINER,
    SKIP_REFUSED_TYPE,
    SKIP_UNSUPPORTED_TYPE,
    SKIP_URL_CHECK,
)
from .utils import parse_position_str

logger = logging.getLogger(__name__)

#: colorcet's "glasbey_cool": 256 distinct colors from the blue/green/purple range, avoiding red-green
#: pairs. gEAR uses the same palette (gear.colorblind.CATEGORICAL_PALETTE). Used in order, repeating,
#: when colorblind mode is on.
#:
#: :meta hide-value:
COLORBLIND_PALETTE = tuple(colorcet.glasbey_cool)
#: Hi-C color scale used when colorblind mode is on.
COLORBLIND_HIC_COLORSCALE = "cividis"

# TODO: Add a linker mark so that all tracks can be zoomable together.

def build_tracks(track_descriptors: list, options: RenderOptions | None = None) -> BuildResult:
    """
    Builds a Gosling track or view for each UCSC Trackhub track stanza.

    Tracks keep the hub's order. MultiWig children are drawn in their parent's place, and Hi-C tracks
    are wrapped in a square HiCViewSpec. A track that can't be drawn is logged and reported in
    BuildResult.skipped with a reason code. Tracks hidden with "visibility hide" are left out without
    being reported.

    Palette colors (RenderOptions.palette, or colorblind mode) go to tracks in hub order, including tracks
    that are hidden or fail the URL check, so a track keeps its color when another track is hidden or fixed.
    Hi-C tracks (drawn with a color scale) and refused or unsupported types take no color.

    Args:
        track_descriptors (list): A list of dictionaries, each representing a UCSC Trackhub track stanza.
        options (RenderOptions, optional): How to draw the tracks. Defaults to RenderOptions().

    Returns:
        BuildResult: The rendered tracks, the skipped tracks, and whether a Hi-C track was drawn.

    Raises:
        TrackUrlError: If options.url_check is "error" and a track's data URL fails the check.
    """
    options = options or RenderOptions()
    result = BuildResult()

    colors = options.palette or (COLORBLIND_PALETTE if options.colorblind else None)
    color_cycle = itertools.cycle(colors) if colors else None
    hic_colorscale = options.hic_colorscale or (
        COLORBLIND_HIC_COLORSCALE if options.colorblind else DEFAULT_HIC_COLORSCALE
    )
    type_map = {**TRACK_TYPE_MAP, **options.builders}

    def skip(stanza, reason, message, parent=None):
        logger.warning(message)
        result.skipped.append(SkippedTrack(
            track=stanza.get("track"),
            label=stanza.get("shortLabel"),
            type=stanza.get("type"),
            reason=reason,
            message=message,
            parent=parent,
        ))

    def create_track(stanza, parent=None):
        """Create the spec for one stanza, or report why it can't be drawn and return None."""
        name = stanza.get("track")
        track_type = stanza.get("type")
        if track_type in options.refuse:
            skip(stanza, SKIP_REFUSED_TYPE,
                 f"Track '{name}' ({track_type}) was skipped: {options.refuse[track_type]}", parent)
            return None

        spec = TrackSpecFactory.create_track(
            stanza,
            type_map=type_map,
            default_visibility=options.default_visibility,
            x_axis=options.x_axis,
            url_check=options.url_check,
            width=options.width,
            height=options.height,
            visibility_scale=options.visibility_scale,
        )
        if spec is None:
            skip(stanza, SKIP_UNSUPPORTED_TYPE,
                 f"Track '{name}' was skipped because its type '{track_type}' is not supported.", parent)
            return None

        if isinstance(spec, HiCSpec):
            spec.colorscale = hic_colorscale
        elif color_cycle is not None:
            spec.color = next(color_cycle)

        # A hidden track is never drawn, so its URL doesn't matter. MultiWig members are drawn
        # whatever their own visibility, so they are always checked.
        if spec.visibility == "hide" and parent is None:
            return spec
        problem = spec.url_problem()
        if problem:
            if options.url_check == "error":
                raise TrackUrlError(f"Track '{name}' can't be drawn because {problem}.")
            skip(stanza, SKIP_URL_CHECK, f"Track '{name}' was skipped because {problem}.", parent)
            return None
        return spec

    rendered_tracks = []
    multiwig_groups = {}

    # Step 1: Separate MultiWig parents from normal tracks
    for track in track_descriptors:
        if track.get("container") == "multiWig":
            multiwig_groups[track["track"]] = {
                "stanza": track,
                "visibility": track.get("visibility", options.default_visibility),
                "members_seen": 0,
                "tracks": [],
                "index": len(rendered_tracks)
            }
            rendered_tracks.append(None)
            continue

        parent = track.get("parent")
        if parent and parent in multiwig_groups and track.get("type") == "bigWig":
            # Create the child now so palette colors follow hub order.
            group = multiwig_groups[parent]
            group["members_seen"] += 1
            child_instance = create_track(track, parent=parent)
            if child_instance:
                group["tracks"].append(child_instance)
            continue

        spec_instance = create_track(track)
        if spec_instance is None:
            continue

        if isinstance(spec_instance, HiCSpec):
            view = HiCViewSpec(
                title=spec_instance.title, ident=spec_instance.ident, visibility=spec_instance.visibility,
                width=options.width, highlight=options.hic_highlight,
            )
            view.add_member(spec_instance)
            rendered_track = view.render(prefix=options.prefix)
            if rendered_track:
                result.hic_found = True
        else:
            rendered_track = spec_instance.render(prefix=options.prefix)
        if rendered_track:
            rendered_tracks.append(rendered_track)

    # Step 2: Handle container overlays
    for parent_id, group in multiwig_groups.items():
        if group["visibility"] == "hide":
            logger.info(f"View '{parent_id}' is hidden (visibility hide) and was left out.")
            continue

        if not group["tracks"]:
            if group["members_seen"]:
                message = f"MultiWig container '{parent_id}' was skipped because none of its tracks could be drawn."
            else:
                message = f"MultiWig container '{parent_id}' was skipped because it has no bigWig tracks."
            skip(group["stanza"], SKIP_EMPTY_CONTAINER, message)
            continue

        view_height = options.height
        if options.scale_multiwig_height:
            view_height *= options.visibility_scale.get(group["visibility"], 1.0)
        multiwig_view = MultiWigSpec(
            title=group["stanza"].get("shortLabel") or parent_id, ident=parent_id, visibility=group["visibility"],
            width=options.width, height=view_height,
        )
        for child_instance in group["tracks"]:
            multiwig_view.add_member(child_instance)

        rendered_tracks[group["index"]] = multiwig_view.render(prefix=options.prefix)

    result.tracks = [t for t in rendered_tracks if t is not None]
    return result

def compile_track_stanzas(
    track_descriptors: list,
    coords: str | None = None,
    *,
    options: RenderOptions | None = None,
) -> gos.View:
    """
    Compiles a list of UCSC Trackhub track stanzas into a vertical Gosling View.

    This is build_tracks() followed by gos.vertical(). Callers that need the skipped-track report,
    or their own layout, should call build_tracks() instead.

    Args:
        track_descriptors (list): A list of dictionaries, each representing a UCSC Trackhub track stanza.
        coords (str, optional): Initial genomic coordinates for the view, as "chr:start-end". Defaults to None.
        options (RenderOptions, optional): How to draw the tracks. Defaults to RenderOptions().

    Returns:
        gos.View: A vertical Gosling View containing all tracks and containers.

    Raises:
        TrackUrlError: If options.url_check is "error" and a track's data URL fails the check.
    """
    result = build_tracks(track_descriptors, options)
    final_view = gos.vertical(*result.tracks)

    if coords:
        return zoom_view_to_domain(final_view, coords)
    return final_view

def zoom_view_to_domain(view, position_str):
    """
    Zooms a Gosling view to a specified genomic domain with padding.

    Args:
        view: A Gosling view object to be updated.
        position_str (str): A string representing the genomic position in the format expected by `parse_position_str`.

    Returns:
        The updated Gosling view object with its xDomain set to the specified genomic coordinates plus padding.

    Notes:
        Adds a base padding of 1500 base pairs to both sides of the specified genomic interval.
    """

    BASE_PADDING = 1500  # base padding on each side of gene

    chrom, start, end = parse_position_str(position_str)

    # Set the x domain of the track to the gene coordinates
    view = view.properties(
        xDomain=gos.GenomicDomain(
            chromosome=chrom, interval=[start - BASE_PADDING, end + BASE_PADDING]
        )
    )
    return view