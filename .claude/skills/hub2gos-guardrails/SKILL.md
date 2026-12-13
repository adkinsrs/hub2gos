---
name: hub2gos-guardrails
description: Test-first isolation, spec-fidelity rules, and public API compatibility for hub2gos. Use when fixing a bug or GitHub issue, changing hub parsing or validation, changing a track or view encoding, changing a public function used by gEAR, or editing quick_viewer.html.
---

# hub2gos Engineering Guardrails

hub2gos turns a hub description into a Gosling spec. It never reads, downloads, or changes the genomic data files themselves. Most of the risk is in a spec that quietly differs from what the hub declared, or in a public API change that breaks gEAR.

## 1. Test-first isolation (mandatory for bug fixes)

- **Never** write a bug fix and its regression test in the same step without the user checking the test first.
- When fixing a bug or resolving a GitHub issue:
  1. Write a regression test against the **unmodified** code. It must reproduce the reported behavior: a wrong stanza dict, a wrong spec node, a validation result, or an exception.
  2. Run it and confirm it fails **for the expected reason**. That means an assertion about the reported behavior, not an `ImportError`, a fixture error, or a real network call.
  3. Stop and summarize the failing test before writing the fix, unless the user says to do both in one pass. Give the test name, the command, and the line that shows the failure.
- Put the test in the module's own file (`tests/test_<module>.py`), in a class for the issue or area. Start its docstring with `Regression for #<issue>:` when there is an issue number.
- To show a test fails on old code, check out the base commit in a temporary `git worktree` and run it there. Never stash, revert, or swap files in the main working tree.
- New features and hardening still need tests, but they don't need the stop in step 3.

## 2. Spec fidelity

The spec must reflect the hub as written. When hub2gos has to depart from the hub, it says so: in a log message, the docstring, and the README.

- **Data URLs:** use `gos_url`, then `bigDataUrl`, as written. The only allowed changes are resolving a relative URL against the file that contains it, and the optional redirect resolution in the parser. Never rewrite hosts, extensions, or paths to make a track "work".
- **Index files:** the index URL is derived from the data URL with a fixed suffix (`.tbi`, `.bai`). If you change that rule, update the README table.
- **No hidden data access:** spec building must not fetch, open, or sniff data files. Checks on data URLs stay at the level of scheme and extension.
- **Track set and order:** emit tracks in hub order. Multiwig children go into their parent's slot. Don't add tracks the hub didn't declare (no automatic annotation or assembly tracks).
- **Skipped tracks:** a track can be skipped for an unsupported type, `visibility hide`, a missing URL, or a failed URL check. Each skip must be logged with the track name and reason, and never dropped silently.
- **Color:** keep the hub's `color`, normalized to `rgb(...)`. Only an explicit option may override it, such as a palette passed in by the caller. Default colors are documented constants.
- **Visibility:** the mapping (`hide` omitted, `dense` base height, `full` 1.5× base height) is part of the contract. Change it on purpose and record it in the changelog.
- **IDs:** track and view ids (`{prefix}track-{track}`, `{prefix}view-{track}`) must be unique within a spec and stable from run to run. Callers find nodes by id (`utils.find_node_by_id`) and use them for linking.
- **Coordinates:** keep chromosome names as written (`chr1` and `1` are different). Coordinate strings are `chr:start-end`. Zoom padding is a named constant and documented. Never guess an assembly; standard-mode hubs need it passed in.
- **Determinism:** the same input gives the same spec. No timestamps, random ids, or dependence on dict order beyond insertion order.
- **Schema validity:** every spec the compiler returns must pass `gos` schema validation (`to_dict()` succeeds).

## 3. Remote hub safety

- Remote fetches are http/https only, with a timeout. The private, loopback, and link-local IP checks in `_is_safe_public_http_url` must stay in force on every new fetch path, including redirect targets.
- Never follow a hub's URLs to local file paths when the hub itself is remote.
- New ways for callers to control fetching (a custom fetcher, an allow-private flag) must default to the safe behavior.

## 4. quick_viewer.html

This is a development viewer, not part of the package. It is the one place where the guardrail against changing data behind the user's back applies directly, because it renders the spec.

- Pass the pasted spec to `gosling.embed` unchanged. Don't add tracks, assemblies, or data sources, and don't repair or rewrite fields. If the spec is invalid, show the error.
- Show errors to the user as they arrive. Don't swallow or reword them.
- Keep it as one self-contained static file. No backend, no storage of specs, no analytics, and no third-party requests other than the pinned `gosling.js` module.
- Tests and the package must never depend on it.

## 5. Public API and gEAR compatibility

- Before you change a public function or class (see "Public API" in the project CLAUDE.md), read gEAR's matching code (`lib/gear/trackhub.py`, `www/api/resources/gosling_spec.py`) if a checkout is available. Say whether the change moves the two closer together or further apart.
- Raise specific exceptions with messages written for the person who wrote the hub. gEAR shows these to its users.
- Keep gEAR-only behavior out of the package: page layout, HiGlass lookups, domain allowlists, assembly policy. Add an option or extension point instead.
- Breaking changes get a `CHANGELOG.md` entry under `Changed` or `Removed`.

## 6. Dependency and diff hygiene

- **No unapproved dependencies:** runtime dependencies are `requests`, `gosling` and `colorcet`. Don't add packages to `[project].dependencies` without approval. Optional features go behind an extra (for example `hub2gos[convert]`), and only with approval.
- Use stable, non-deprecated `gosling` APIs that work across the supported range (`gosling>=0.3.0`). gEAR pins `gosling==0.3.0`.
- Keep the diff scoped to the task, at roughly 150–200 lines of logic changes or fewer. Don't refactor unrelated modules or reformat untouched files.

## 7. Required verification summary

When you present finished changes, include a **Verification Summary**:

1. **Assumptions made:** hub mode, assembly, the track types involved, and URL forms (relative or absolute, `gos_url` or `bigDataUrl`).
2. **Invariants checked:** URLs passed through as written, track order and skip logging, colors and visibility, id uniqueness, schema validity, and determinism, as relevant.
3. **Public API impact:** none, compatible addition, or breaking change, with the matching changelog entry. Also say whether the change affects how gEAR will consume the package.
4. **Edge cases excluded:** boundary conditions left out of scope on purpose.
5. **Verification command and result:** the exact command (for example `pytest tests/test_parser.py -k fetch_trackdb`) and its pass/fail line. For `quick_viewer.html` changes, give the manual steps you ran in the browser.
