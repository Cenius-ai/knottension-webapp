# Using KnotTension

Every command below was run against a fresh store; the output shown is the real output.

## 1. The home screen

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

## 2. Projects

```sh
$ python3 knottension.py new wall-hanging --rows 40
Created project 'wall-hanging' with a target of 40 rows
Next: python3 knottension.py row wall-hanging --add 1

$ python3 knottension.py projects
IDX  PROJECT                          ROWS  TARGET       CORD
─────────────────────────────────────────────────────────────
  1  wall-hanging                        0      40          -

Next: python3 knottension.py open wall-hanging
```

`open` is the status board for one project — rows, progress bar, timestamps and the saved
cord plan:

```sh
$ python3 knottension.py open wall-hanging
wall-hanging
────────────────────────────────────────────────────────────────────────
 Rows            12/40 (30%)
 Bar             [#########---------------------]
 Started         2025-05-04 09:12:41
 Updated         2025-05-04 09:18:02
────────────────────────────────────────────────────────────────────────
 Cord plan       No cord plan yet
 Work it out:    python3 knottension.py cord wall-hanging -k square-knot -l 1.5m -c 8
────────────────────────────────────────────────────────────────────────
 Next: python3 knottension.py row wall-hanging --add 1
       python3 knottension.py cord wall-hanging -k square-knot -l 1.5m -c 8
```

Rename keeps rows and the cord plan. Delete asks first:

```sh
$ python3 knottension.py rename wall-hanging throw
Renamed 'wall-hanging' to 'throw'
Next: python3 knottension.py open throw

$ python3 knottension.py delete throw
Delete project 'throw' and its cord plan? [y/N] n
Kept project 'throw'.
```

`--yes` skips the prompt for scripts; a closed stdin counts as "no".

## 3. Counting rows

```sh
$ python3 knottension.py row throw --add 3
Added 3 rows
 throw  3/40 (8%)
 [##----------------------------]

$ python3 knottension.py row throw --undo
Undid 1 row
 throw  2/40 (5%)
 [##----------------------------]
```

A target below the rows you have already counted is refused, and the old target stays:

```sh
$ python3 knottension.py row throw --target 2        # with 3 rows counted
Target 2 is below the 3 rows already counted - target stays 40
$ echo $?
2
```

At the target, the progress line is joined by a completion line:

```sh
$ python3 knottension.py row throw --add 38          # from 2 of 40
Added 38 rows
 throw  40/40 (100%)
 [##############################]
 Pattern complete - 40/40
```

### Interactive counting session

`kt row <name>` with no action flags opens a keypress session — `+` add a row, `-` remove
one, `u` undo the last change, `q` quit. It redraws after every key and saves on exit:

```sh
$ python3 knottension.py row throw
Counting rows for throw.
Keys: + add   - remove   u undo   q quit
 throw  0/40 (0%)
 [------------------------------]
 throw  1/40 (3%)
 [#-----------------------------]
 throw  2/40 (5%)
 [##----------------------------]
 throw  3/40 (8%)
 [##----------------------------]
Saved: throw 3/40 (8%)
```

Pressing `u` after `+` returns the count to its previous value. Ctrl-C saves and exits too.
On a real terminal the block is repainted in place instead of scrolling.

## 4. Planning cord

```sh
$ python3 knottension.py cord throw -k square-knot -l 1.5m -c 8
Cord plan saved to 'throw'
────────────────────────────────────────────────────────────────────────
 Knot            Square Knot (square-knot)
 Take-up factor  4.0
 Length in       1.5m -> 150 cm
 Finished length 150 cm
 Cords           8
 Diameter        4 mm
────────────────────────────────────────────────────────────────────────
 Per cord        630 cm
 Total           5040 cm  (50.4 m)
 Formula         4.0 x 150 cm + 30 cm mounting allowance
 Wastage         Cut one spare cord (9 in total, 56.7 m of 4 mm cord) so a
                 short tail or a frayed end never stops the project.
────────────────────────────────────────────────────────────────────────
 Next: python3 knottension.py open throw
```

- Finished length accepts `150`, `150cm` or `1.5m`; the receipt echoes the normalised cm.
- `-d 3` sets a 3 mm cord diameter (default 4 mm).
- `-f 5` overrides the knot's take-up factor — with 100 cm and 8 cords that gives 530 cm.
- `kt cord throw` with no arguments shows the saved plan (or the working skeleton).

Bad input is rejected before anything is written, with exit code `2`:

```sh
$ python3 knottension.py cord throw -k squar -l 1.5m -c 8
Error: Unknown knot 'squar'. Did you mean: square-knot?
$ python3 knottension.py cord throw -k square-knot -l -3 -c 8
Error: Cord length must be greater than 0
$ python3 knottension.py cord throw -k square-knot -l 1.5m -c 0
Error: Cord count must be a whole number of 1 or more - got '0'
```

## 5. The knot reference

```sh
$ python3 knottension.py knots
13 knots

ID                    NAME                 CATEGORY       TAKE-UP       TENSION
───────────────────────────────────────────────────────────────────────────────
square-knot           Square Knot          flat               4.0    1.5-2.5 kg
alternating-square    Alternating Square   flat               4.4    1.5-2.5 kg
double-half-hitch     Double Half Hitch    hitches            3.6    2.0-3.0 kg
...
```

Search by substring (`kt knots sinnet`), filter by category (`kt knots -C hitches`), or
jump straight to one knot by id or name:

```sh
$ python3 knottension.py knots square knot
Square Knot (square-knot)
────────────────────────────────────────────────────────────────────────
 Category        flat
 Take-up factor  4.0  (finished length x factor + 30 cm)
 Tension range   1.5-2.5 kg
 Tension note    Pull each pair away from the core, never up, so the knot stays
                 square and flat.
 How to tension  Hang a 1 kg weight on the core cord, tie, then check the knot
                 sits square before adding 0.5 kg.
────────────────────────────────────────────────────────────────────────
 Plan cord with:
   python3 knottension.py cord <project> -k square-knot -l 1.5m -c 8
```

A search that matches nothing says so and points back to the full list:

```sh
$ python3 knottension.py knots zzzz
No knots match 'zzzz'.
Run 'python3 knottension.py knots' to list all 13 knots.
```

## 6. Help

```sh
$ python3 knottension.py help            # every command, grouped, with examples
$ python3 knottension.py help cord       # one group: home, projects, rows, cord, knots
$ python3 knottension.py --help          # argparse usage and flags
```

`help` closes with the exit-code table (`0` success, `2` bad input, `3` store unreadable
or newer schema), and no line it prints is wider than 80 columns.

## 7. A whole project, start to finish

```sh
python3 knottension.py new wall-hanging --rows 40
python3 knottension.py cord wall-hanging -k square-knot -l 1.5m -c 8
python3 knottension.py row wall-hanging --add 1        # repeat, or use the interactive mode
python3 knottension.py open wall-hanging               # 12/40 (30%), 630 cm each, 50.4 m total
```

Nothing is stored anywhere else: quit the shell, come back tomorrow, and the rows and the
cord plan are still there in `knottension_data.json`.
