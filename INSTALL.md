# Installing KnotTension

KnotTension is one Python file with no third-party dependencies. Installation is
optional and takes seconds; it only adds a `kt` console script for convenience.

## Prerequisites (installed by you, never by `install.sh`)

| Requirement | Why | Check |
| --- | --- | --- |
| Python 3.9 or newer | the only runtime | `python3 --version` |
| `pip` for that interpreter | installs the optional `kt` console script | `python3 -m pip --version` |

Nothing else is needed: no compiler, no database server, no `libsqlite3-dev`, no node.
`install.sh` never calls `sudo`, `apt-get`, `apk`, `yum`, `brew` or any system package
manager, and it never starts a service.

## Step 1 — install

```sh
cd knottension
sh install.sh          # or: bash install.sh
```

`install.sh` will:

1. upgrade `pip`, `setuptools` and `wheel` (an old pip silently fails modern editable
   installs);
2. run `pip install -r requirements.txt` — a no-op, because the manifest has no pins;
3. install the `kt` console script (`pip install -e .`), falling back to `--user`, and
   printing a note if the environment forbids both;
4. run an import self-check so a broken install fails here rather than at first use;
5. **exit.** There is no server and nothing is left running.

Re-running it is safe and idempotent.

## Step 2 — optional sample data

```sh
sh seed.sh
```

Creates three realistic projects (`linen wall hanging`, `plant hanger`, `market bag`) with
row progress and cord plans. It prints `already there` for anything that exists, so
running it twice never duplicates a project.

## Step 3 — run

```sh
python3 knottension.py                    # home screen
python3 knottension.py new wall-hanging --rows 40
python3 knottension.py row wall-hanging --add 12
python3 knottension.py cord wall-hanging -k square-knot -l 1.5m -c 8
```

If Step 1 installed the console script, every command also works as `kt ...`
(`kt new wall-hanging --rows 40`). Without it, `sh kt ...` behaves identically.

## Step 4 — verify

```sh
python3 -m unittest discover -v     # 66 tests, all passing
sh demo.sh                          # every feature, non-interactive, temp store
```

## Step 5 — where your data lives

`knottension_data.json` is created next to `knottension.py` on the first write. Writes are
atomic (temp file + `os.replace`). A damaged file is moved to
`knottension_data.json.bak` and the tool continues with an empty list; a file written by a
newer schema is refused with exit code `3` and left untouched.

## Environment variables (all optional)

| Variable | Default | Purpose |
| --- | --- | --- |
| `KNOTTENSION_DATA` | `./knottension_data.json` next to the script | use a different store file |
| `NO_COLOR` | unset | set it to disable colour output |
| `PYTHON` | `python3` | interpreter used by `install.sh` / `seed.sh` / `demo.sh` |

KnotTension needs no configuration to run: with no environment variables set at all it
creates its store on first write. It reads no `.env` file, holds no secrets and makes no
network calls.

## Uninstalling

```sh
python3 -m pip uninstall knottension     # removes the `kt` console script
rm knottension_data.json                 # optional: your projects
```

Deleting the directory removes everything else — there is no database, cache or config
outside it.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `python3: command not found` | install Python 3.9+ (your OS package manager, once, by you) |
| `note: console script not installed` | harmless — use `sh kt ...` or `python3 knottension.py ...` |
| `Error: ... was written by a newer KnotTension (schema 2); ...` (exit 3) | your data file came from a newer version; upgrade the tool or restore an older file. The file is left untouched. |
| `knottension_data.json could not be read ... moved it to ...bak` | the old file is kept as `.bak`; recreate projects with `kt new`, or inspect the backup |
| Colours look wrong in a log | `--no-color`, or `NO_COLOR=1` |
