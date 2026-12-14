# User guide

This guide covers using hub2gos from Python: loading a hub, turning its tracks into a Gosling spec, and choosing how the tracks are drawn. For installation, the command line, and the file formats hub2gos supports, see the [overview](index.rst). For each function and class, see the API reference on the same page.

## Loading a hub

`load_hub()` reads a `hub.txt` file from a local path or an `http(s)://` URL and returns its track stanzas as a list of dicts.

```python
from hub2gos import load_hub

# Standard mode: hub.txt points to genomes.txt, which points to one trackDb.txt per assembly
stanzas = load_hub("https://example.com/hub/hub.txt", assembly="mm10")

# useOneFile mode: the tracks are in hub.txt itself, so no assembly is needed
stanzas = load_hub("path/to/hub.txt")
```

In standard mode, a relative `bigDataUrl` is resolved against the trackDb file that contains it. Each stanza is validated. A hub or stanza with a problem raises `HubValidationError`, whose message names the track and the problem and is written for the hub's author. `HubValidationError` is a `ValueError`, so existing `except ValueError` code also catches it.

If you read the hub files yourself, parse them with `parse_hub_from_file()` (useOneFile mode) or `fetch_trackdb_path()` and `parse_tracks_from_trackdb()` (standard mode). Then validate them with `validate_hub_contents()` and `validate_track_contents()`. All of these can be imported from `hub2gos` itself, as can `load_hub()`, `build_tracks()`, `compile_track_stanzas()` and `RenderOptions`.

### Remote hubs: public addresses only

When `load_hub()` is given a URL, it fetches the hub's text files (hub.txt, genomes.txt and trackDb.txt) only from http(s) URLs that resolve to a public address. This applies to redirect targets as well: each one is checked before it is requested. A URL that resolves to a private, loopback or link-local address, such as `localhost`, `10.x.x.x` or `169.254.169.254`, raises `HubValidationError` without being requested.

The same check applies when a track's `bigDataUrl` is resolved to its final URL in standard mode. There, a problem doesn't stop the hub loading: the track keeps its `bigDataUrl` as written, and a warning is logged.

The reason is that a web application often passes a hub URL from its users straight to `load_hub()`, and the request is then made from the application's server. Without this check, a user could point the server at addresses only it can reach, such as an internal service, a cloud provider's metadata address, or the server itself, and read back what they return. This is called server-side request forgery. Making public addresses the only default keeps an application safe without it having to add its own check.

To load a hub that isn't on a public address:

* Pass a local file path instead of a URL. Files on disk are read directly, with no address check.
* Pass `allow_private_urls=True` to `load_hub()` (or `parse_tracks_from_trackdb()`), or `--allow-private-urls` on the command line, for example for a hub on a local development server. This turns the check off for that call, so only use it with hub URLs you trust, never with one a user typed in.

The check has one known limit. It looks up the host name to check the address, and the request then looks the name up again to connect. Someone who controls a domain's DNS can answer the first lookup with a public address and the second with an internal one, so the request reaches an address that was never checked. This is called DNS rebinding. If your application passes any URL a user gives it to `load_hub()`, also block the server from reaching internal addresses at the network level (for example with an egress proxy or firewall rules), or accept hub URLs only from domains you trust.

Each fetch has a timeout (`FETCH_TIMEOUT`, 10 seconds). This limits how long hub2gos waits to connect, and then how long it waits between chunks of data. It doesn't limit total download time, so a large or slow file that keeps sending data isn't cut off. hub2gos never downloads track data such as BAM or bigWig files: Gosling reads those in the browser, straight from the URLs in the spec.

## Building a spec

There are two ways to turn stanzas into Gosling:

* `compile_track_stanzas(stanzas, coords=None, options=None)` returns one vertical `gos.View` holding every track, ready to save with `view.to_json()`. `coords` such as `"chr1:1000000-2000000"` sets where the view opens, with 1,500 bp of padding on each side.
* `build_tracks(stanzas, options=None)` returns a `BuildResult`. Use it when you lay the tracks out yourself, for example in a `gos.stack` with your own annotation track, or when you want to know which tracks were left out.

```python
import gosling as gos
from hub2gos import build_tracks, RenderOptions

result = build_tracks(stanzas, RenderOptions(width=600, prefix="left-"))

panel = gos.stack(*result.tracks).properties(id="left-view", spacing=0)

for skipped in result.skipped:
    print(skipped.reason, skipped.message)
```

A `BuildResult` has three fields:

| Field | Contents |
| :--- | :--- |
| `tracks` | The rendered tracks and views (`gos.Track` or `gos.View`), in hub order. They aren't wrapped in a stack or a view, and have no `linkingId`. |
| `skipped` | A `SkippedTrack` for each track that was left out (see [Skipped tracks](#skipped-tracks)). |
| `hic_found` | `True` if at least one Hi-C track was drawn. A hidden Hi-C track doesn't count. |

The same stanzas and options always give the same output.

## Rendering options

Pass a `RenderOptions` to either function. Every field is optional, and the object can't be changed once created. An invalid value raises `ValueError` when you create it.

| Option | Default | What it does |
| :--- | :--- | :--- |
| `width` | `1180` | Width of every track and view, in pixels. Hi-C views are `width` × `width`. |
| `height` | `50` | Base height of a track, in pixels, before the visibility factor. |
| `prefix` | `""` | Prepended to every id (see [Track and view ids](#track-and-view-ids)). Use different prefixes to draw the same hub twice in one spec. |
| `visibility_scale` | `{"dense": 1.0, "full": 1.5}` | Height factor for each visibility. Visibilities not listed, such as `"pack"` or `"squish"`, use 1.0. `"hide"` can't be listed. |
| `scale_multiwig_height` | `False` | Also apply `visibility_scale` to multiWig views. By default they use the base height. |
| `default_visibility` | `"dense"` | Visibility for a stanza with no `visibility` field. |
| `x_axis` | `"none"` | Where each track draws its genomic axis: `"none"`, `"top"` or `"bottom"`. |
| `url_check` | `"skip"` | What to do when a data URL can't be streamed: `"skip"` leaves the track out and reports it; `"error"` raises `TrackUrlError`. |
| `colorblind` | `False` | Use the colorblind palette and the `"cividis"` Hi-C color scale (see [Colors](#colors)). |
| `palette` | `None` | Your own track colors, used in place of the hub's (see [Colors](#colors)). |
| `hic_colorscale` | `None` | HiGlass color scale for Hi-C tracks: `"viridis"`, `"grey"`, `"warm"`, `"spectral"`, `"cividis"`, `"bupu"`, `"rdbu"`, `"hot"` or `"pink"` (`HIC_COLORSCALES` in `hub2gos.tracks`). `None` means `"cividis"` in colorblind mode and `"bupu"` otherwise. |
| `hic_highlight` | `None` | `(chromosome, start, end)` to mark with a box on every Hi-C matrix (see [Hi-C tracks](#hi-c-tracks)). |
| `builders` | `{}` | Your own `TrackSpec` subclass for a track type (see [Track type policy](#track-type-policy)). |
| `refuse` | `{}` | Track types to leave out, each with a reason (see [Track type policy](#track-type-policy)). |

A track with `visibility hide` is always left out.

## Skipped tracks

`build_tracks()` never drops a track silently. Each track it leaves out is logged as a warning on the `hub2gos` logger and listed in `result.skipped` as a `SkippedTrack`:

| Field | Contents |
| :--- | :--- |
| `track` | The stanza's `track` name. |
| `label` | The stanza's `shortLabel`. |
| `type` | The stanza's `type`. |
| `reason` | A reason code (below). |
| `message` | A sentence for the hub's author, saying what was skipped and why. |
| `parent` | For a multiWig member, the container's `track` name; otherwise `None`. |

`skipped.to_dict()` gives a plain dict, for example to send in a JSON response.

| Reason code | Meaning |
| :--- | :--- |
| `url_check` | The data URL can't be streamed by Gosling: it isn't an absolute `http(s)://` URL, or it doesn't end with the suffix the track type needs. The hub's author should fix the URL. |
| `refused_type` | The track type is listed in `RenderOptions.refuse`. |
| `unsupported_type` | hub2gos has no builder for the track type. |
| `empty_container` | A multiWig container with no bigWig tracks that could be drawn. |

Each code is also a constant in `hub2gos.options`: `SKIP_URL_CHECK`, `SKIP_REFUSED_TYPE`, `SKIP_UNSUPPORTED_TYPE` and `SKIP_EMPTY_CONTAINER`.

Tracks hidden with `visibility hide` are left out on purpose and aren't reported. Their URLs aren't checked. The exception is a multiWig member: members are always checked, even inside a hidden container, so a bad member URL is reported either way.

In a multiWig container, a member that fails is left out of the overlay and reported with its `parent`. The first member left keeps the y-axis. If no members are left, the container is dropped and reported as `empty_container`, and the rest of the spec is still built.

With `url_check="error"`, the first bad URL raises `TrackUrlError` instead.

The URL check looks only at the URL's text. hub2gos never fetches the data files, so a URL that passes can still point at a missing file; view the spec to confirm the data loads.

## Colors

Each track uses its stanza's `color`. The parser turns a UCSC color such as `255,0,0` into `rgb(255,0,0)`. A stanza with no color is drawn orange. A palette replaces those colors:

* `RenderOptions(colorblind=True)` uses `COLORBLIND_PALETTE`, colorcet's 256-color `glasbey_cool` palette, which avoids red-green pairs.
* `RenderOptions(palette=[...])` uses your own colors. It takes precedence over the colorblind palette, but `colorblind=True` still sets the Hi-C color scale.

Palette colors go to tracks in hub order and repeat if there are more tracks than colors. Every track of a supported type that isn't refused takes the next color, multiWig members included, even when the track is hidden or fails its URL check. Hi-C tracks take no color, because they are drawn with a color scale; neither do refused or unsupported tracks. So the colors depend only on the hub. Two panels drawn from the same hub with different widths or prefixes get the same colors, and fixing or un-hiding one track doesn't change the others.

## Track type policy

An application can decide which track types to draw and how, without changing hub2gos.

```python
from hub2gos import RenderOptions
from hub2gos.tracks import VcfSpec

class MyVcfSpec(VcfSpec):
    def get_encoding(self, width, height, prefix="", is_child=False):
        track = super().get_encoding(width, height, prefix, is_child)
        return track.properties(opacity=0.8)

options = RenderOptions(
    builders={"vcfTabix": MyVcfSpec},
    refuse={"bam": "BAM tracks are too resource-intensive. Use BigWig or BigBed instead."},
)
```

* `builders` maps a track type to a `TrackSpec` subclass. It is merged over the built-in map, so it can also add a type. A builder takes the same constructor arguments as `TrackSpec`.
* `refuse` maps a track type to a reason. Those tracks are left out and reported as `refused_type`, with the message `Track '<name>' (<type>) was skipped: <reason>`. The reason is shown as written, so it can be shown to users. Refusal wins over `builders`.

To reject a type when a hub is uploaded, before anything is drawn, validate with the list of types you accept:

```python
from hub2gos import validate_track_contents

validate_track_contents(stanzas, allowed_types=["bigWig", "bigBed", "bigInteract", "hic", "vcfTabix"])
```

A track whose data file has the wrong ending, such as a bigWig called `signal.txt`, would otherwise be left out with reason `url_check` every time the hub is drawn. To tell the hub's author at upload instead, list the track types to check:

```python
validate_track_contents(
    stanzas,
    check_extensions=["bigWig", "vcfTabix"],
    file_names={"signal": "signal.bw"},  # optional: files not uploaded yet
)
```

* `check_extensions` checks each listed type against the endings in its track class's `URL_EXTENSIONS`: `.bw` or `.bigwig` for bigWig, `.vcf.gz` for vcfTabix, `.bed.gz` for bigBed, `.bam` for BAM. The file checked is the one Gosling will read: `gos_url` if set, otherwise `bigDataUrl`. A query string is ignored, and case doesn't matter. A wrong ending raises `HubValidationError` naming the track and the accepted endings.
* Leave out types you convert before drawing. A bigBed is still `.bb` until you point `gos_url` at a `.bed.gz`. bigInteract and Hi-C tracks read HiGlass tilesets, which have no file ending, so listing them raises `ValueError`.
* `file_names` maps a track name to a file name to check instead of the track's URL, for a file that hasn't been uploaded yet.

The check looks only at the name. hub2gos doesn't fetch the file, or check that a `.vcf.gz` or `.bed.gz` has its `.tbi` index next to it.

## Hi-C tracks

Each Hi-C track is drawn in its own square view, `width` pixels on each side, with id `{prefix}view-{track}`. The matrix inside has id `{prefix}track-{track}`.

`RenderOptions(hic_highlight=("chr7", 100000, 200000))` draws a translucent yellow box over that region on both axes of every Hi-C matrix, for example around the gene being viewed. The chromosome name must match the hub's exactly (`chr7` and `7` are different), and the positions must be whole numbers with `0 <= start < end`. The box is a track with id `{prefix}highlight-{track}`. Its look is set by `HIC_HIGHLIGHT_COLOR`, `HIC_HIGHLIGHT_OPACITY` and `HIC_HIGHLIGHT_STROKE_WIDTH` in `hub2gos.views`.

## Track and view ids

Ids are stable, so you can find a node in the spec (for example with `hub2gos.utils.find_node_by_id`) or link to it.

| Node | Id |
| :--- | :--- |
| A track, including a multiWig member | `{prefix}track-{track}` |
| A multiWig view | `{prefix}view-{track}` |
| A Hi-C view | `{prefix}view-{track}` |
| A Hi-C highlight box | `{prefix}highlight-{track}` |

`{track}` is the stanza's `track` name. The parsers reject a stanza without one; for a dict you build yourself with no `track`, the `shortLabel` is used as written.

## Hub extension fields

hub2gos reads extra stanza fields that start with `gos_`. The UCSC Genome Browser ignores them, so a hub with them still works there.

| Field | Track types | What it does |
| :--- | :--- | :--- |
| `gos_url` | Any | The URL Gosling reads instead of `bigDataUrl`. Use it for formats Gosling can't read directly: a bgzipped, tabix-indexed `.bed.gz` for a bigBed track, or a HiGlass tileset for bigInteract and Hi-C tracks. Relative `gos_url` values are not resolved, so write an absolute URL. |
| `gos_flip` | bigInteract | `on`, `true`, `yes` or `1` draws the arcs downward. |

Every `gos_*` field reaches the track's spec as `spec.gos_options`, so a custom builder can read fields of its own.

## Logging

hub2gos logs through the standard `logging` module, under the `hub2gos` logger, and never prints. By default the messages are discarded. To see them, configure logging in your own code:

```python
import logging

logging.basicConfig(level=logging.WARNING)
```

Skipped tracks are logged as warnings. Hidden tracks and the tracks being created are logged at info level.
