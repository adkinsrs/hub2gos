"""
Command line interface to convert UCSC TrackHub trackDb files into Gosling JSON specifications.
"""

import argparse
import logging
import sys

from .parser import load_hub
from .build import compile_track_stanzas
from .options import RenderOptions
from .tracks import VALID_X_AXES, DEFAULT_X_AXIS

logger = logging.getLogger(__name__)

def main():
    """
    Entrypoint for the CLI
    """

    parser = argparse.ArgumentParser(description="Convert UCSC TrackHub track information to a Gosling Spec")
    parser.add_argument("hub_file", help="Path or http(s) URL to a hub.txt file. Supports both standard and useOneFile modes.")
    parser.add_argument("-o", "--output", help="Output JSON file path (prints to stdout if omitted)")
    parser.add_argument("-c", "--coords", help="Optional coordinates to set starting domain of tracks. Must be in the format 'chr:start-end' (e.g., 'chr1:1000000-2000000')", default="NA")
    parser.add_argument("-a", "--assembly", help="Optional genome assembly (e.g., 'hg38', 'mm10'). If not provided, will throw an error in standard mode. This value is not used in useOneFile mode.", default=None)
    parser.add_argument("--x-axis", choices=VALID_X_AXES, default=DEFAULT_X_AXIS, help="Where each track draws its genomic x-axis (default: %(default)s)")
    parser.add_argument("--colorblind", action="store_true", help="Replace the hub's track colors with a colorblind-friendly palette, and use the 'cividis' color scale for Hi-C tracks")
    parser.add_argument("--strict-urls", action="store_true", help="Stop with an error when a track's data URL can't be streamed by Gosling, instead of warning and leaving the track out")
    parser.add_argument("--allow-private-urls", action="store_true", help="Fetch a hub URL even if it, or a URL it leads to, is on a private or local address (e.g. a development server at localhost). Only use with hubs you trust")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable detailed logging output")

    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()

    # Determine log level based on the command line flag
    log_level = logging.DEBUG if args.verbose else logging.WARNING

    # Configure the logger
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S"
    )

    if args.coords == "NA":
        args.coords = None

    logger.info(f"Running hub2gos with hub_file={args.hub_file}, output={args.output}, coords={args.coords}, assembly={args.assembly}")

    # Run the pipeline
    stanzas = load_hub(args.hub_file, args.assembly, allow_private_urls=args.allow_private_urls)
    options = RenderOptions(
        x_axis=args.x_axis,
        url_check="error" if args.strict_urls else "skip",
        colorblind=args.colorblind,
    )
    gos_view = compile_track_stanzas(stanzas, args.coords, options=options)
    json_output = gos_view.to_json(indent=2)

    if args.output:
        with open(args.output, "w") as out:
            out.write(json_output)
    else:
        print(json_output)

if __name__ == "__main__":
    main()