"""
Takes an existing UCSC Trackhub track stanza and returns the appropriate Gosling Track or View Spec subclass instance.
"""

import logging

from .components import DEFAULT_STANZA_VISIBILITY, BamSpec, BigWigSpec, BedSpec, BigInteractSpec, VcfSpec, HiCSpec
from .containers import MultiWigSpec

logger = logging.getLogger(__name__)

#: The built-in track spec class for each UCSC track type. Callers change it through
#: RenderOptions.builders and RenderOptions.refuse, not by editing this dict.
TRACK_TYPE_MAP = {
    "bam": BamSpec,
    "bigWig": BigWigSpec,
    "bigBed": BedSpec,
    "bigInteract": BigInteractSpec,
    "vcfTabix": VcfSpec,
    "hic": HiCSpec,
}

#: The container class name for each UCSC container type.
VIEW_TYPE_MAP = {
    "multiWig": "MultiWigSpec",
}

class TrackSpecFactory:
    """
    Factory class to create Gosling TrackSpec instances based on UCSC Trackhub track stanzas.
    """

    @staticmethod
    def create_track(stanza: dict, type_map: dict | None = None,
                     default_visibility: str = DEFAULT_STANZA_VISIBILITY, **options):
        """
        Create a Gosling TrackSpec instance based on the provided UCSC Trackhub track stanza.

        Args:
            stanza (dict): A parsed track stanza.
            type_map (dict, optional): Track type -> TrackSpec subclass. Defaults to TRACK_TYPE_MAP.
            default_visibility (str, optional): Visibility for a stanza without one. Defaults to "dense".
            **options: Extra keyword arguments for the TrackSpec constructor, such as x_axis or url_check.

        Returns:
            TrackSpec or None: The spec instance, or None if the track type is not supported.
        """
        track_type = stanza.get("type")
        spec_class = (TRACK_TYPE_MAP if type_map is None else type_map).get(track_type)

        if not spec_class:
            return None

        logger.info(f"Creating {spec_class.__name__} for track: {stanza.get('track')} with type: {track_type}")
        logger.debug(f"Track stanza: {stanza}")

        # Every "gos_*" field goes to the spec, which reads the ones it understands (e.g. gos_flip).
        gos_options = {key: value for key, value in stanza.items() if key.startswith("gos_")}

        return spec_class(
            data_url=stanza.get("gos_url") or stanza.get("bigDataUrl"),
            color=stanza.get("color", "orange"),
            title=stanza.get("shortLabel") or stanza.get("longLabel") or "Track",
            ident=stanza.get("track"),
            visibility=stanza.get("visibility", default_visibility),
            gos_options=gos_options,
            **options,
        )

class ViewSpecFactory:
    """
    Factory class to create Gosling ViewSpec instances based on UCSC Trackhub view stanzas.
    """

    @staticmethod
    def create_view(stanza: dict) -> getattr:
        """
        Create a Gosling ViewSpec instance based on the provided UCSC Trackhub view stanza.
        """
        view_type = stanza.get("container")
        if view_type == "multiWig":
            return MultiWigSpec(
                title=stanza.get("shortLabel") or stanza.get("longLabel") or "MultiWig View",
                ident=stanza.get("track"),
                visibility=stanza.get("visibility", "dense")
            )
        return None
