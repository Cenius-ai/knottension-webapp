# KnotTension — complete Full-stack app command-line tool example app

Clone it. Run it. Own it. **KnotTension** is a complete, Apache-2.0-licensed command-line tool in Full-stack app — full source, demo data included. KnotTension is a clean, minimal, single-file Python command-line tool (standard library only) for macrame makers. Self-host KnotTension on your own infrastructure, or open it on [cenius.ai](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp) to request changes and get a KnotTension fresh build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![KnotTension demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="KnotTension command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="KnotTension command-line tool screenshot 2"/>

## Architecture

No external services required: the entire command-line tool runs from this Full-stack app repo (25 files). `./install.sh` gets you from a fresh clone to a running instance with sample data in a single step. Installation walkthrough: [`INSTALL.md`](INSTALL.md).

## Features

- Pattern row counter
- Cord length calculator by project
- Knot type reference with tension notes
- Projects with local JSON persistence
- Input validation and metric parsing

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Every command below was run against a fresh store; the output shown is the real output.

### 1. The home screen

```sh
$ python3 knottension.py
KnotTension 1.0.0  row counter · cord calculator · knot reference
─────────────────────────────────────────────────────────────────

No projects yet. KnotTension counts rows, plans cord and explains knots.
  1. python3 knottension.py new blanket --rows 40
  2. python3 knottension.py row blanket --add 1
  3. python3 knottension.py cord blanket -k square-knot -l 1.5m -c 8
```

With projects saved, the same command becomes a status table plus one Next hint:

```sh
$ python3 knottension.py
KnotTension 1.0.0  row counter · cord calculator · knot reference
─────────────────────────────────────────────────────────────────

IDX  PROJECT                         PROGRESS        TARGET       CORD
──────────────────────────────────────────────────────────────────────
  1  linen wall hanging              18/40 (45%)         40     50.4 m
  2  plant hanger                    24/24 (100%)        24     23.4 m
  3  market bag                      0/60 (0%)           60     30.7 m

Next: python3 knottension.py row "linen wall hanging" --add 1
```

### 2. Projects

```sh
$ python3 knottension.py new wall-hanging --rows 40
Created project 'wall-hanging' with a target of 40 rows
Next: python3 knottension.py row wall-hanging --add 1

$ python3 knottension.py projects
IDX  PROJECT                          ROWS  TARGET       CORD
─────────────────────────────────────────────────────────────
  1  wall-hanging                        0      40          -

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I get KnotTension running locally?

Clone this repository and run `./install.sh`, then start the app as described in [`INSTALL.md`](INSTALL.md). KnotTension is fully self-hostable — no external services are required to try it.

### Is KnotTension free for commercial use?

The code is under the Apache-2.0 license, which allows commercial use without restriction. You can build, sell, and deploy it freely. Full text: [LICENSE](LICENSE).

### Can non-developers customise KnotTension?

Describe what you want changed on [cenius.ai](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp) — no code editing needed; the platform produces a fresh build you can download and deploy.

### What is KnotTension built with?

Powered by Full-stack app. This repo is the real thing — full source, seed data, and all — ready to clone and start up. Highlights include cord length calculator by project.

### How do I customise KnotTension's branding?

Absolutely. [Open it on cenius.ai](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp) and remix it there — platform modifications come with full rebrand and relicense rights over your derivative, so the result is entirely yours.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix KnotTension on the marketplace](https://cenius.ai/marketplace/p/knottension?ref=gh&utm_campaign=knottension-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
