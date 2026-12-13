# KnotTension — design direction

Committed for this product; every screen consumes these tokens. The machine-readable
source of truth is `THEME` at the top of `knottension.py` — this file is the rationale.

## Archetype and surface

| Decision | Value |
| --- | --- |
| Archetype | CLI (a terminal product — no web surface, no server, no touch targets) |
| Style family | calm-precise |
| Surface | terminal dark — the only honest surface for a CLI |
| Density | compact (a project line per row, no blank-line padding inside a block) |
| Type | system monospace, one ramp only; no downloading, no `@fontsource` needed |
| Layout | aligned terminal columns, help-first output, box-drawing rules |
| Shape language | monospace, no chrome: one `─` rule per block, no boxes drawn around text |

## Palette

| Token | Value | Used for |
| --- | --- | --- |
| accent | `oklch(0.58 0.12 50)` / `#b26232` | the primary status only: a progress line, a "Pattern complete" line |
| accent (ANSI form) | `\033[38;2;178;98;50m` (24-bit, from the hex) | the same accent on a colour terminal |
| neutral text | the terminal's own foreground | everything else — no second palette |
| dim | `\033[2m` | secondary hints (a "no target set" note) |

Rules that follow from the accent:

- **One accent, one job.** It marks primary status and nothing else. Never a second accent,
  never a gradient, never a theme picker.
- **No colour-only signal.** "Pattern complete" is words plus a full progress bar; the
  accent is decoration on top. Strip `NO_COLOR=1` and every screen still reads correctly.
- **Colour is optional by construction.** It is enabled only on a TTY and never when
  `NO_COLOR` is set or `--no-color` is passed. The product has no dependency on ANSI at
  all (`docs/USAGE.md` output was captured with colour off).
- **Contrast.** Body text is the terminal's foreground on the terminal's background; the
  accent (`#b26232`) is used for short status strings only, always accompanied by words.

## Typography and layout

- One type ramp: monospace, default weight. `bold()` marks a screen or project title;
  `dim()` marks hints; nothing else changes weight or style.
- **80 columns is the hard limit.** Every renderer pads to fixed column widths and wraps
  long values (`field_lines`, `command_hint`); the test suite asserts no line of any screen
  exceeds 80 characters, including with 30-character project names.
- Tables are `HEADER` + one box-drawing rule + rows, columns aligned left for text and
  right for numbers, so a tick of a digit never shifts a column.
- Two-space column gaps; one blank line between blocks; no indentation beyond one leading
  space inside a block.
- Numbers are formatted for a maker: `150 cm`, `50.4 m`, `1.5-2.5 kg`, `4.0` for factors.

## Micro-interaction rules

- Every screen ends with a copy-pasteable **Next** line (quoted when a project name has a
  space) so the tool always answers "what now?".
- Empty states explain the tool and hand over a runnable command; error states name what
  was wrong and what to do, on stderr, with a distinct exit code (`2` input, `3` store).
- The interactive row counter redraws in place on a TTY, prints appended blocks on a pipe,
  and always prints `Saved: <project> <progress>` when it exits.

## What this product deliberately is not

No web UI, no dashboard, no login (a single-user local CLI has no principal to
authenticate), no network, no colour themes, no diagrams or images, no imperial units.
Those are stated non-goals in the plan and every one of them would be dead weight on a
terminal tool.
