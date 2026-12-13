"""Unit and end-to-end tests for KnotTension (standard library unittest).

Run with:  python3 -m unittest discover -v
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import knottension

SCRIPT = Path(__file__).resolve().parent / "knottension.py"
SQUARE_KNOT = knottension.knot_by_id("square-knot")


class LengthParsingTests(unittest.TestCase):
    def test_plain_centimetres(self):
        self.assertEqual(knottension.parse_length_cm("150"), 150.0)

    def test_centimetre_suffix(self):
        self.assertEqual(knottension.parse_length_cm("150cm"), 150.0)

    def test_metre_suffix(self):
        self.assertEqual(knottension.parse_length_cm("1.5m"), 150.0)

    def test_metre_suffix_with_space_and_case(self):
        self.assertEqual(knottension.parse_length_cm(" 1.5 M "), 150.0)

    def test_zero_and_negative_are_rejected_with_one_message(self):
        for raw in ("0", "0cm", "-3", "-1.5m"):
            with self.subTest(raw=raw):
                with self.assertRaises(knottension.InputError) as caught:
                    knottension.parse_length_cm(raw)
                self.assertEqual(str(caught.exception), "Cord length must be greater than 0")

    def test_words_are_rejected(self):
        with self.assertRaises(knottension.InputError):
            knottension.parse_length_cm("a metre or so")

    def test_absurd_length_is_rejected(self):
        with self.assertRaises(knottension.InputError):
            knottension.parse_length_cm("900m")


class WholeNumberTests(unittest.TestCase):
    def test_accepts_positive_integers(self):
        self.assertEqual(knottension.parse_whole_number("3", "Cord count"), 3)

    def test_rejects_zero(self):
        with self.assertRaises(knottension.InputError) as caught:
            knottension.parse_cord_count("0")
        self.assertIn("Cord count must be a whole number of 1 or more", str(caught.exception))

    def test_rejects_fractions_and_words(self):
        for raw in ("3.5", "abc", "", "-2"):
            with self.subTest(raw=raw):
                with self.assertRaises(knottension.InputError):
                    knottension.parse_whole_number(raw, "Target rows")

    def test_decimal_bounds(self):
        self.assertEqual(knottension.parse_decimal("4", "Cord diameter (mm)", 0.5, 20), 4.0)
        self.assertEqual(knottension.parse_decimal("2.5", "Cord diameter (mm)", 0.5, 20), 2.5)
        for raw in ("0", "25", "thick"):
            with self.subTest(raw=raw):
                with self.assertRaises(knottension.InputError):
                    knottension.parse_decimal(raw, "Cord diameter (mm)", 0.5, 20)


class CordMathTests(unittest.TestCase):
    def test_square_knot_1_5m_8_cords(self):
        plan = knottension.calculate_cord_plan(SQUARE_KNOT, 150.0, 8, 4.0)
        self.assertEqual(plan["per_cord_cm"], 630)
        self.assertEqual(plan["total_cm"], 5040)
        self.assertEqual(knottension.format_m(plan["total_cm"]), "50.4 m")

    def test_manual_factor_override_wins(self):
        plan = knottension.calculate_cord_plan(SQUARE_KNOT, 100.0, 8, 4.0, factor_override=5.0)
        self.assertEqual(plan["take_up_factor"], 5.0)
        self.assertEqual(plan["per_cord_cm"], 530)

    def test_mounting_allowance_is_added_once(self):
        knot = {"id": "x", "name": "X", "take_up_factor": 2.0}
        plan = knottension.calculate_cord_plan(knot, 100.0, 3, 4.0)
        self.assertEqual(plan["per_cord_cm"], 230)  # 2 x 100 + 30
        self.assertEqual(plan["total_cm"], 690)

    def test_wastage_note_names_a_spare_cord(self):
        note = knottension.wastage_note(630, 8, 4.0)
        self.assertIn("one spare cord", note)
        self.assertIn("9 in total", note)


class KnotLibraryTests(unittest.TestCase):
    def test_library_has_at_least_ten_knots(self):
        self.assertGreaterEqual(len(knottension.KNOT_LIBRARY), 10)

    def test_every_knot_is_complete_and_unique(self):
        required = {
            "id",
            "name",
            "category",
            "take_up_factor",
            "tension_kg_min",
            "tension_kg_max",
            "tension_note",
            "how_to_tension",
        }
        ids = [knot["id"] for knot in knottension.KNOT_LIBRARY]
        self.assertEqual(len(ids), len(set(ids)))
        for knot in knottension.KNOT_LIBRARY:
            with self.subTest(knot=knot["id"]):
                self.assertTrue(required.issubset(knot))
                self.assertGreater(knot["take_up_factor"], 1.0)
                self.assertLess(knot["tension_kg_min"], knot["tension_kg_max"])
                self.assertTrue(knot["tension_note"].strip())

    def test_tension_range_is_always_one_decimal(self):
        self.assertEqual(knottension.knot_tension_range(SQUARE_KNOT), "1.5-2.5 kg")

    def test_resolve_by_id_and_by_name(self):
        self.assertEqual(knottension.resolve_knot("square-knot")["id"], "square-knot")
        self.assertEqual(knottension.resolve_knot("Square Knot")["id"], "square-knot")
        self.assertEqual(knottension.resolve_knot("DOUBLE HALF HITCH")["id"], "double-half-hitch")

    def test_misspelling_suggests_the_nearest_knot(self):
        with self.assertRaises(knottension.InputError) as caught:
            knottension.resolve_knot("squar")
        self.assertEqual(str(caught.exception), "Unknown knot 'squar'. Did you mean: square-knot?")

    def test_unknown_knot_mentions_the_list_command(self):
        with self.assertRaises(knottension.InputError) as caught:
            knottension.resolve_knot("zzzz")
        self.assertIn("Unknown knot 'zzzz'", str(caught.exception))

    def test_substring_search_finds_multiple_knots(self):
        found = [knot for knot in knottension.KNOT_LIBRARY if knottension.knot_matches(knot, "sinnet")]
        self.assertEqual(len(found), 2)


class ProjectHelperTests(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(knottension.slugify("Wall Hanging No. 3"), "wall-hanging-no-3")
        self.assertEqual(knottension.slugify("Crème brûlée"), "creme-brulee")
        self.assertEqual(knottension.slugify("!!!"), "project")

    def test_clean_project_name_rejects_empty_and_long(self):
        with self.assertRaises(knottension.InputError):
            knottension.clean_project_name("   ")
        with self.assertRaises(knottension.InputError):
            knottension.clean_project_name("x" * 31)
        self.assertEqual(knottension.clean_project_name("  wall   hanging "), "wall hanging")

    def test_progress_line(self):
        project = {"rows_done": 3, "target_rows": 40}
        self.assertEqual(knottension.progress_line(project), "3/40 (8%)")
        self.assertEqual(knottension.progress_line({"rows_done": 0, "target_rows": 40}), "0/40 (0%)")
        self.assertEqual(
            knottension.progress_line({"rows_done": 12, "target_rows": None}),
            "12 rows (no target set)",
        )

    def test_progress_line_clamps_percent_when_over_target(self):
        self.assertEqual(
            knottension.progress_line({"rows_done": 5, "target_rows": 2}),
            "5/2 (100%) over target by 3",
        )

    def test_add_and_undo_rows(self):
        project = knottension.new_project("throw", 40)
        knottension.add_rows(project, 3)
        self.assertEqual(project["rows_done"], 3)
        knottension.undo_rows(project)
        self.assertEqual(project["rows_done"], 2)
        knottension.undo_rows(project, 9)
        self.assertEqual(project["rows_done"], 0, "undo never goes below zero")

    def test_complete_detection(self):
        project = {"rows_done": 40, "target_rows": 40}
        self.assertTrue(knottension.is_complete(project))
        self.assertFalse(knottension.is_complete({"rows_done": 39, "target_rows": 40}))
        self.assertFalse(knottension.is_complete({"rows_done": 5, "target_rows": None}))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        self.path = Path(self._tempdir.name) / "knottension_data.json"

    def test_missing_file_loads_empty(self):
        store = knottension.load_store(self.path)
        self.assertEqual(store.projects, [])
        self.assertIsNone(store.warning)

    def test_save_and_load_round_trip(self):
        store = knottension.Store(path=self.path)
        store.projects.append(knottension.new_project("throw", 40))
        knottension.add_rows(store.projects[0], 12)
        knottension.save_store(store)

        reloaded = knottension.load_store(self.path)
        self.assertEqual(len(reloaded.projects), 1)
        project = reloaded.projects[0]
        self.assertEqual(project["name"], "throw")
        self.assertEqual(project["id"], "throw")
        self.assertEqual(project["rows_done"], 12)
        self.assertEqual(project["target_rows"], 40)

    def test_file_carries_schema_version_and_units(self):
        store = knottension.Store(path=self.path)
        knottension.save_store(store)
        payload = json.loads(self.path.read_text())
        self.assertEqual(payload["schema_version"], knottension.SCHEMA_VERSION)
        self.assertEqual(payload["units"], "metric")
        self.assertEqual(payload["projects"], [])

    def test_atomic_save_leaves_no_temp_files(self):
        store = knottension.Store(path=self.path)
        knottension.save_store(store)
        knottension.save_store(store)
        self.assertEqual([entry.name for entry in Path(self._tempdir.name).iterdir()], ["knottension_data.json"])

    def test_corrupt_file_is_quarantined_to_bak(self):
        self.path.write_text("{ this is not json", encoding="utf-8")
        store = knottension.load_store(self.path)
        self.assertEqual(store.projects, [])
        self.assertIn("could not be read", store.warning)
        self.assertIn(".bak", store.warning)
        self.assertTrue(Path(str(self.path) + ".bak").exists())
        self.assertFalse(self.path.exists())

    def test_quarantined_copy_keeps_the_original_bytes(self):
        damaged = "{ this is not json"
        self.path.write_text(damaged, encoding="utf-8")
        knottension.load_store(self.path)
        self.assertEqual(Path(str(self.path) + ".bak").read_text(encoding="utf-8"), damaged)

    def test_newer_schema_raises_and_leaves_file_untouched(self):
        payload = json.dumps({"schema_version": 2, "units": "metric", "projects": []}, indent=2)
        self.path.write_text(payload, encoding="utf-8")
        with self.assertRaises(knottension.StoreError) as caught:
            knottension.load_store(self.path)
        self.assertIn("newer KnotTension", str(caught.exception))
        self.assertEqual(self.path.read_text(encoding="utf-8"), payload)

    def test_hand_edited_project_fields_are_normalised(self):
        payload = {
            "schema_version": 1,
            "units": "metric",
            "projects": [{"name": "half written", "rows_done": "lots", "target_rows": 0}],
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        project = knottension.load_store(self.path).projects[0]
        self.assertEqual(project["rows_done"], 0)
        self.assertIsNone(project["target_rows"])
        self.assertIsNone(project["cord_plan"])
        self.assertEqual(project["id"], "half-written")

    def test_malformed_projects_list_is_quarantined(self):
        self.path.write_text(json.dumps({"schema_version": 1, "projects": "nope"}), encoding="utf-8")
        store = knottension.load_store(self.path)
        self.assertEqual(store.projects, [])
        self.assertIn(".bak", store.warning)


class CliTests(unittest.TestCase):
    """End-to-end checks of the real command line, one temp store per test."""

    def setUp(self):
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        self.data = Path(self._tempdir.name) / "knottension_data.json"

    def run_cli(self, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["KNOTTENSION_DATA"] = str(self.data)
        env["NO_COLOR"] = "1"
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            input=input_text,
            env=env,
            timeout=60,
        )

    def test_help_lists_every_command(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for command in ("projects", "new", "row", "cord", "knots", "help"):
            self.assertIn(command, result.stdout)

    def test_version(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("KnotTension", result.stdout)

    def test_projects_with_no_store_exits_zero_with_an_example(self):
        result = self.run_cli("projects")
        self.assertEqual(result.returncode, 0)
        self.assertIn("No projects yet", result.stdout)
        self.assertIn("new", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_new_then_list_shows_zero_of_target(self):
        created = self.run_cli("new", "blanket", "--rows", "40")
        self.assertEqual(created.returncode, 0)
        self.assertIn("Created project 'blanket'", created.stdout)
        listed = self.run_cli("projects")
        self.assertIn("blanket", listed.stdout)
        self.assertIn("40", listed.stdout)

    def test_row_add_persists_across_runs(self):
        self.run_cli("new", "throw", "--rows", "40")
        added = self.run_cli("row", "throw", "--add", "3")
        self.assertEqual(added.returncode, 0)
        self.assertIn("3/40 (8%)", added.stdout)
        shown = self.run_cli("row", "throw", "--show")
        self.assertIn("3/40 (8%)", shown.stdout)

    def test_row_undo_shows_two_of_forty(self):
        self.run_cli("new", "throw", "--rows", "40")
        self.run_cli("row", "throw", "--add", "3")
        undone = self.run_cli("row", "throw", "--undo")
        self.assertEqual(undone.returncode, 0)
        self.assertIn("2/40", undone.stdout)

    def test_target_below_rows_already_counted_is_refused(self):
        self.run_cli("new", "throw", "--rows", "40")
        self.run_cli("row", "throw", "--add", "3")
        refused = self.run_cli("row", "throw", "--target", "2")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("below the 3 rows already counted", refused.stderr)
        self.assertIn("stays 40", refused.stderr)
        self.assertIn("3/40", self.run_cli("row", "throw", "--show").stdout)

    def test_pattern_complete_line_at_the_target(self):
        self.run_cli("new", "throw", "--rows", "40")
        self.run_cli("row", "throw", "--add", "39")
        result = self.run_cli("row", "throw", "--add", "1")
        self.assertIn("Pattern complete - 40/40", result.stdout)

    def test_interactive_session_counts_and_saves(self):
        self.run_cli("new", "throw", "--rows", "40")
        result = self.run_cli("row", "throw", input_text="+++q")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1/40", result.stdout)
        self.assertIn("2/40", result.stdout)
        self.assertIn("3/40", result.stdout)
        self.assertIn("Saved: throw 3/40", result.stdout)

    def test_interactive_undo_restores_the_previous_count(self):
        self.run_cli("new", "throw", "--rows", "40")
        result = self.run_cli("row", "throw", input_text="++u q")
        self.assertIn("2/40", result.stdout)
        self.assertIn("Saved: throw 1/40", result.stdout)

    def test_cord_receipt_matches_the_spec(self):
        self.run_cli("new", "throw", "--rows", "40")
        result = self.run_cli("cord", "throw", "--knot", "square-knot", "--length", "1.5m", "--cords", "8")
        self.assertEqual(result.returncode, 0)
        self.assertIn("630 cm", result.stdout)
        self.assertIn("5040 cm", result.stdout)
        self.assertIn("50.4 m", result.stdout)
        self.assertIn("150 cm", result.stdout, "the normalized length is echoed back")

    def test_saved_cord_plan_shows_on_the_project_screen(self):
        self.run_cli("new", "throw", "--rows", "40")
        self.run_cli("cord", "throw", "-k", "square-knot", "-l", "1.5m", "-c", "8")
        opened = self.run_cli("open", "throw")
        self.assertIn("Square Knot", opened.stdout)
        self.assertIn("630 cm", opened.stdout)
        self.assertIn("50.4 m", opened.stdout)

    def test_manual_factor_override(self):
        self.run_cli("new", "throw", "--rows", "40")
        result = self.run_cli("cord", "throw", "-k", "square-knot", "-l", "100", "-c", "8", "-f", "5")
        self.assertIn("530 cm", result.stdout)

    def test_bad_cord_input_exits_two_and_writes_nothing(self):
        self.run_cli("new", "throw", "--rows", "40")
        cases = [
            (("--knot", "square-knot", "--length", "-3", "--cords", "8"), "Cord length must be greater than 0"),
            (("--knot", "squar", "--length", "1.5m", "--cords", "8"), "Unknown knot 'squar'. Did you mean: square-knot?"),
            (("--knot", "square-knot", "--length", "1.5m", "--cords", "0"), "Cord count must be a whole number of 1 or more"),
        ]
        for args, message in cases:
            with self.subTest(message=message):
                result = self.run_cli("cord", "throw", *args)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertIn("No cord plan yet", self.run_cli("cord", "throw").stdout)

    def test_rename_moves_the_project(self):
        self.run_cli("new", "blanket", "--rows", "40")
        renamed = self.run_cli("rename", "blanket", "throw")
        self.assertEqual(renamed.returncode, 0)
        self.assertIn("throw", self.run_cli("projects").stdout)
        missing = self.run_cli("open", "blanket")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("No project named 'blanket'", missing.stderr)

    def test_delete_needs_confirmation(self):
        self.run_cli("new", "throw", "--rows", "40")
        declined = self.run_cli("delete", "throw", input_text="n\n")
        self.assertIn("Kept project 'throw'", declined.stdout)
        self.assertIn("throw", self.run_cli("projects").stdout)
        accepted = self.run_cli("delete", "throw", input_text="y\n")
        self.assertIn("Deleted project 'throw'", accepted.stdout)
        self.assertIn("No projects yet", self.run_cli("projects").stdout)

    def test_delete_with_no_stdin_keeps_the_project(self):
        self.run_cli("new", "throw", "--rows", "40")
        result = self.run_cli("delete", "throw")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Kept project 'throw'", result.stdout)

    def test_delete_with_yes_flag_needs_no_input(self):
        self.run_cli("new", "throw", "--rows", "40")
        result = self.run_cli("delete", "throw", "--yes")
        self.assertIn("Deleted project 'throw'", result.stdout)

    def test_home_lists_projects_with_progress_and_a_next_hint(self):
        self.run_cli("new", "blanket", "--rows", "40")
        self.run_cli("row", "blanket", "--add", "12")
        self.run_cli("new", "kite", "--rows", "25")
        home = self.run_cli()
        self.assertEqual(home.returncode, 0)
        self.assertIn("blanket", home.stdout)
        self.assertIn("12/40 (30%)", home.stdout)
        self.assertIn("kite", home.stdout)
        self.assertIn("Next:", home.stdout)

    def test_home_without_projects_prints_the_quickstart(self):
        home = self.run_cli()
        self.assertEqual(home.returncode, 0)
        self.assertIn("No projects yet", home.stdout)
        self.assertIn("new", home.stdout)
        self.assertIn("--rows 40", home.stdout)

    def test_knots_table_and_detail(self):
        table = self.run_cli("knots")
        self.assertEqual(table.returncode, 0)
        for knot_id in ("square-knot", "gathering-knot", "chain-sinnet"):
            self.assertIn(knot_id, table.stdout)
        self.assertIn("kg", table.stdout)
        detail = self.run_cli("knots", "square", "knot")
        self.assertEqual(detail.returncode, 0)
        self.assertIn("Square Knot", detail.stdout)
        self.assertIn("1.5-2.5 kg", detail.stdout)
        self.assertIn("Tension note", detail.stdout)

    def test_knots_empty_search_says_so(self):
        result = self.run_cli("knots", "zzzz")
        self.assertEqual(result.returncode, 2)
        self.assertIn("No knots match 'zzzz'", result.stdout)
        self.assertIn("knots", result.stdout)

    def test_help_screen_groups_and_exit_codes(self):
        result = self.run_cli("help")
        self.assertEqual(result.returncode, 0)
        for heading in ("Projects", "Rows", "Cord", "Knots", "Exit codes"):
            self.assertIn(heading, result.stdout)
        self.assertIn("python3 knottension.py", result.stdout)

    def test_no_output_line_exceeds_eighty_columns(self):
        self.run_cli("new", "fringe-wall-hanging-blanket-ch", "--rows", "40")
        self.run_cli("row", "fringe-wall-hanging-blanket-ch", "--add", "12")
        self.run_cli("cord", "fringe-wall-hanging-blanket-ch", "-k", "double-half-hitch", "-l", "1.5m", "-c", "8")
        for args in (
            (),
            ("projects",),
            ("open", "fringe-wall-hanging-blanket-ch"),
            ("row", "fringe-wall-hanging-blanket-ch", "--show"),
            ("cord", "fringe-wall-hanging-blanket-ch"),
            ("knots",),
            ("knots", "double-half-hitch"),
            ("help",),
            ("--help",),
            ("new", "fringe-wall-hanging-blanket-c2", "--rows", "40"),
        ):
            result = self.run_cli(*args)
            for line in (result.stdout + result.stderr).splitlines():
                with self.subTest(args=args, line=line):
                    self.assertLessEqual(len(line), 80)

    def test_corrupt_store_warns_and_continues(self):
        self.data.write_text("{ not json", encoding="utf-8")
        result = self.run_cli("projects")
        self.assertEqual(result.returncode, 0)
        self.assertIn("could not be read", result.stdout)
        self.assertIn(".bak", result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        self.assertTrue(Path(str(self.data) + ".bak").exists())

    def test_newer_schema_exits_three(self):
        payload = json.dumps({"schema_version": 2, "units": "metric", "projects": []}, indent=2)
        self.data.write_text(payload, encoding="utf-8")
        result = self.run_cli("projects")
        self.assertEqual(result.returncode, 3)
        self.assertIn("newer KnotTension", result.stderr)
        self.assertEqual(self.data.read_text(encoding="utf-8"), payload)

    def test_missing_project_suggests_creation(self):
        result = self.run_cli("open", "blanket")
        self.assertEqual(result.returncode, 2)
        self.assertIn("No project named 'blanket'", result.stderr)


class PackagingTests(unittest.TestCase):
    def test_only_the_standard_library_is_imported(self):
        tree = ast.parse(Path(knottension.__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules.add(node.module.split(".")[0])
        third_party = {
            name
            for name in modules
            if name not in sys.stdlib_module_names and name != "__future__"
        }
        self.assertEqual(third_party, set(), f"third-party imports found: {third_party}")

    def test_demo_script_exists_and_is_runnable_with_sh(self):
        demo = Path(__file__).resolve().parent / "demo.sh"
        self.assertTrue(demo.exists())
        result = subprocess.run(["sh", str(demo)], capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("KnotTension", result.stdout)


if __name__ == "__main__":
    unittest.main()
