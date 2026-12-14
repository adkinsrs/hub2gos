# hub2gos

[![PyPI Version](https://img.shields.io/pypi/v/hub2gos)](https://pypi.org/project/hub2gos/) [![Supported Python Versions](https://img.shields.io/pypi/pyversions/hub2gos)](https://pypi.org/project/hub2gos/) [![License](https://img.shields.io/github/license/adkinsrs/hub2gos)](https://github.com/adkinsrs/hub2gos/blob/main/LICENSE)

[![Tests](https://github.com/adkinsrs/hub2gos/actions/workflows/test.yml/badge.svg)](https://github.com/adkinsrs/hub2gos/actions/workflows/test.yml) [![codecov](https://codecov.io/github/adkinsrs/hub2gos/graph/badge.svg?token=8AXL4214PT)](https://codecov.io/github/adkinsrs/hub2gos)

Transpiler to map a [UCSC Trackhub](https://genome.ucsc.edu/goldenpath/help/hgTrackHubHelp.html) configuration to a [Gosling spec](https://gosling-lang.org/docs/)

## Installation

Install the package directly from PyPI:

```bash
pip install hub2gos
```

## Quickstart

To compile a UCSC trackhub into a Gosling specification from the command line, simply point the transpiler at your hub.txt file:

```bash
python -m hub2gos.cli path/to/hub.txt
```

hub2gos supports both the standard [UCSC Trackhub mode](https://genome.ucsc.edu/goldenpath/help/hgTrackHubHelp.html#Setup) and the [useOneFile mode](https://genome.ucsc.edu/goldenpath/help/hgTracksHelp.html#UseOneFile).

## Using hub2gos from Python

```python
from hub2gos import load_hub, build_tracks, compile_track_stanzas, RenderOptions

stanzas = load_hub("https://example.com/hub/hub.txt", assembly="mm10")

# One vertical view, ready to save
view = compile_track_stanzas(stanzas, "chr1:1000000-2000000")
print(view.to_json(indent=2))

# Or the tracks on their own, to place in your own layout, plus a report of what was left out
result = build_tracks(stanzas, RenderOptions(colorblind=True))
for skipped in result.skipped:
    print(skipped.reason, skipped.message)
```

The [user guide](https://adkinsrs.github.io/hub2gos/user_guide.html) covers every rendering option, the skipped-track report, colors, Hi-C views, track ids, and the `gos_*` hub fields. The [API reference](https://adkinsrs.github.io/hub2gos/) documents each function and class.

## Running with Docker

The hub2gos tool can also be run in a Docker container.

```bash
docker run -v $(pwd):/data ghcr.io/adkinsrs/hub2gos /data/hub.txt
```

## CLI Usage

```text
usage: python -m hub2gos.cli [-h] [-o OUTPUT] [-c COORDS] [-a ASSEMBLY]
                             [--x-axis {none,top,bottom}] [--colorblind]
                             [--strict-urls] [--allow-private-urls] [-v]
                             hub_file

Convert UCSC TrackHub track information to a Gosling Spec

positional arguments:
  hub_file              Path or http(s) URL to a hub.txt file. Supports both standard and useOneFile modes.

options:
  -h, --help            show this help message and exit
  -o, --output OUTPUT   Output JSON file path (prints to stdout if omitted)
  -c, --coords COORDS   Optional coordinates to set starting domain of tracks.
                        Must be in the format 'chr:start-end' (e.g., 'chr1:1000000-2000000')
  -a, --assembly ASSEMBLY
                        Optional genome assembly (e.g., 'hg38', 'mm10').
                        If not provided, will throw an error in standard mode.
                        This value is not used in useOneFile mode.
  --x-axis {none,top,bottom}
                        Where each track draws its genomic x-axis (default: none)
  --colorblind          Replace the hub's track colors with a colorblind-friendly palette,
                        and use the 'cividis' color scale for Hi-C tracks
  --strict-urls         Stop with an error when a track's data URL can't be streamed by Gosling,
                        instead of warning and leaving the track out
  --allow-private-urls  Fetch a hub URL even if it, or a URL it leads to, is on a private or local
                        address (e.g. a development server at localhost). Only use with hubs you trust
  -v, --verbose         Enable detailed logging output
```

## Scope and Limitations

`hub2gos` is designed to be a rapid bootstrapping tool, not a comprehensive layout engine or validator.

**What it does:**

* **Automates the boilerplate:** It handles the heavy lifting of translating UCSC track hub syntax into Gosling JSON.
* **Creates a baseline:** It generates a standard, vertical layout of your tracks to get your visualization up and running quickly.

**What it does NOT do:**

* **Validate data paths:** The parser maps the data URLs and file paths exactly as they appear in your track hub files. It does not ping servers or verify that the underlying bigWig or related files actually exist.  You will need to view the visualization to confirm that.
  It does check the URL text: each track's URL must be an absolute `http://` or `https://` URL and, for file types with a suffix in the table below, end with that suffix. A track that fails is left out with a warning, or stops the run with `--strict-urls`.
* **Generate complex layouts:** It will not automatically build highly customized, bespoke mappings or circular views.
* **Genomic annotation tracks** hub2gos does not assume or provide genomic annotation tracks to compare to your tracks. If you want to view an annotation, add a track with a BigBed file (with a .bed.gz path for the "gos_url" property + tabix file)

**The Intended Workflow:**
Use `hub2gos` to generate the initial JSON specification, and then manually adjust the resulting file to tweak colors, configure complex layouts, or refine the visualizations to your exact needs. There is a quick Gosling visualization tool called [quick_viewer.html](https://github.com/adkinsrs/hub2gos/blob/main/quick_viewer.html) that you can use in a browser... just paste the JSON and click the button.

## Input Data Specifications & Compression Rules

When converting a UCSC Track Hub configuration using `hub2gos`, input data URLs must adhere strictly to the coordinate streaming capabilities of modern web browsers. In addition, some UCSC Track Hub file types are not compatible and must have an alternate file path under the `gos_url` property that will be used to read the data into Gosling instead.  Otherwise the transpiler will use the `bigDataUrl` property instead.

This utility will return a Gosling Spec for the UCSC trackhub input, but does not validate that the supplied paths are streamable. There is a HTML page called `quick_viewer.html` on the top-level of this repository that can be used to validate the Gosling visualization itself by passing in the JSON spec.

### Supported Formats & Compression Matrices

| UCSC Track Type | Expected File Suffix(es) | gos_url file? | Tabix Index Required? | Work-in-progress? |
| :--- | :--- | :--- | :--- | :--- |
| **BAM** | `.bam` | No | Yes (`.bam.bai`) | Yes |
| **BigBed** | `.bb`, `.bigbed` | `.bed.gz` | **Yes (BGZF-formatted `.tbi`)** | No |
| **BigInteract** | `.bi`, `.bigInteract` | "beddb" HiGlass tileset | No | No |
| **BigWig** | `.bw`, `.bigwig` | No | No | No |
| **HiC** | `.hic` | "cooler" HiGlass tileset | No | No |
| **VCF** | `.vcf.gz` | No | **Yes (BGZF-formatted `.tbi`)** | Yes |

BigInteract and HiC tracks point at HiGlass tilesets, so only the URL scheme is checked for them. Set `gos_flip on` in a BigInteract stanza to draw its arcs downward.

The BigInteract tileset must be built from a BED file in which the first columns are, in order: chromosome, start, end, and optionally strand. hub2gos draws each row as one arc from start (column 2) to end (column 3). The strand column is read but not used. The other columns are ignored. For splice junctions, a STAR `SJ.out.tab` file already has this layout, so you can aggregate it directly: run `clodius aggregate bedfile --assembly <genome> --chromsizes-filename <chromInfo> <file>`, then `higlass-manage ingest <file>.beddb`. A BED made straight from a bigInteract file does not have this layout: its column 4 is the interaction name, and its strands are in columns 13 and 18.

> ⚠️ **Performance Note on BAM Tracks:** While natively supported by Gosling, rendering BAM files over a broad genomic coordinate range can degrade client-side performance. For better performance, consider converting BAM files to BigWig (for depth density) or BigBed/BED (for structural mutations) during your server pipeline staging.

### Crucial Constraints

None of these contraints will prevent you from generating the Gosling spec JSON. They will however prevent you from streaming the data in the Gosling viewer.

1. **Plaintext Text Files:** Uncompressed tabular streams (e.g., raw `.bed` or `.vcf` text targets) are unsupported for chunked client-side streaming. Text tracking formats must be block-gzipped using `bgzip` before indexing. [Documentation on bgzip](https://www.htslib.org/doc/bgzip.html)
2. **Alternative Compressors:** High-ratio archival compressors such as `bzip2` (`.bz2`) or `xz` (`.xz`) are completely unsupported. These engines do not produce block-level byte partitions, making selective genomic coordinate slicing over network requests impossible.
3. For any track type that recommends serving files on a HiGlass server, you can peruse the [HiGlass documentation](https://docs.higlass.io/) to learn how to set up a HiGlass server, aggregate files with Clodius, and ingest them into HiGlass.

## Citations

* S. LYi, Q. Wang, F. Lekschas and N. Gehlenborg, "Gosling: A Grammar-based Toolkit for Scalable and Interactive Genomics Data Visualization," in IEEE Transactions on Visualization and Computer Graphics, vol. 28, no. 1, pp. 140-150, Jan. 2022, doi: 10.1109/TVCG.2021.3114876.
keywords: {Genomics;Bioinformatics;Data visualization;Tools;Grammar;Biological cells;Visualization;Genomics;declarative specification;visualization grammar},
* Brian J. Raney, Timothy R. Dreszer, Galt P. Barber, Hiram Clawson, Pauline A. Fujita, Ting Wang, Ngan Nguyen, Benedict Paten, Ann S. Zweig, Donna Karolchik, W. James Kent, Track data hubs enable visualization of user-defined genome-wide annotations on the UCSC Genome Browser, Bioinformatics, Volume 30, Issue 7, April 2014, Pages 1003–1005, https://doi.org/10.1093/bioinformatics/btt637

## AI Disclosure

AI coding assistants have been used in this project. This section says where, so readers can judge the code accordingly.

**Written by the author, without AI:** the original parsing logic, the mapping of UCSC track types to Gosling encodings, and the package's architecture. This code was first written for [gEAR](https://github.com/IGS/gEAR) and then moved into this package.

**Generated with AI assistants, then reviewed by the author (up to v0.3.0):** the CI/CD workflows (GitHub Actions, Codecov), the test boilerplate, the documentation templates, and some occasional boilerplate code.

**Written with Claude Code (Anthropic) under the author's direction (after v0.3.0):** the changes that bring gEAR's newer track handling into this package, and the tests for them. This includes:

* the URL checks, colorblind mode, x-axis option, and `HiCViewSpec`;
* the BigInteract update and the `gos_*` field pass-through;
* the VCF and `fetch_trackdb_path` fixes;
* the validation errors;
* `build_tracks()`, `RenderOptions`, and the skipped-track report with reason codes;
* the track type policy (`builders` and `refuse`) and the `allowed_types` upload check;
* the size, id prefix, visibility, and Hi-C color scale options;
* the Hi-C highlight and the colorcet colorblind palette;
* the matching CHANGELOG, README, and user guide text;
* the agent instructions in `.claude/`.

The author chose what to port and how it should behave (for example, keeping BAM support while letting gEAR refuse it, and drawing the Hi-C highlight here rather than in gEAR), and reviewed the changes. Commits written this way carry a `Co-Authored-By: Claude` trailer, so `git log` shows which ones they are. The one exception is the commit that added `.claude/`, which has no trailer.

The `.claude/` directory holds the instructions given to the AI agent, including the rules it must follow. For example, a bug fix starts with a failing test, and the spec must match the hub as written.
