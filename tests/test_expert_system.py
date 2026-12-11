import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from src.expert_system import (
    add_rule,
    apply_operation,
    choose_goal,
    format_set,
    interactive_add_rule,
    load_rules,
    load_sets_from_database,
    main,
    parse_set,
    parse_value,
    print_result,
    run_expert_system,
    save_rules,
)


class ExpertSystemTests(unittest.TestCase):
    def setUp(self):
        self.rules = load_rules()
        self.set_a = {1, 2, 3}
        self.set_b = {3, 4}

    def test_union_rule(self):
        result = run_expert_system(self.set_a, self.set_b, "all", self.rules)
        self.assertEqual(result["operation"], "union")
        self.assertEqual(result["result"], {1, 2, 3, 4})

    def test_intersection_rule(self):
        result = run_expert_system(self.set_a, self.set_b, "common", self.rules)
        self.assertEqual(result["result"], {3})
        self.assertIn("R2", result["explanation"][1])

    def test_direction_of_difference_is_selected(self):
        only_a = run_expert_system(self.set_a, self.set_b, "only_a", self.rules)
        only_b = run_expert_system(self.set_a, self.set_b, "only_b", self.rules)
        self.assertEqual(only_a["result"], {1, 2})
        self.assertEqual(only_b["result"], {4})

    def test_symmetric_difference_rule(self):
        result = run_expert_system(self.set_a, self.set_b, "different", self.rules)
        self.assertEqual(result["result"], {1, 2, 4})

    def test_logical_checks(self):
        self.assertTrue(apply_operation("subset", {1}, {1, 2}))
        self.assertTrue(apply_operation("equal", {1, 2}, {2, 1}))
        self.assertTrue(apply_operation("disjoint", {1}, {2}))

    def test_text_parser_removes_duplicates_and_reads_numbers(self):
        self.assertEqual(parse_set("1 2 2 3.5; текст"), {1, 2, 3.5, "текст"})

    def test_unknown_goal_and_operation_are_rejected(self):
        with self.assertRaises(ValueError):
            run_expert_system(self.set_a, self.set_b, "unknown", self.rules)
        with self.assertRaises(ValueError):
            apply_operation("unknown", self.set_a, self.set_b)

    def test_rule_can_be_added_through_external_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(self.rules, ensure_ascii=False), encoding="utf-8")
            new_rule = {
                "id": "R9",
                "goal": "copy_a",
                "operation": "difference_a",
                "recommendation": "Проверка добавления",
                "explanation": "правило сохранено вне кода",
            }
            add_rule(new_rule, path)
            self.assertEqual(load_rules(path)[-1], new_rule)

    def test_database_from_lab_five_is_used(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "matrices.db"
            connection = sqlite3.connect(path)
            connection.executescript(
                """
                CREATE TABLE matrices (id INTEGER PRIMARY KEY, name TEXT);
                CREATE TABLE matrix_elements (
                    id INTEGER PRIMARY KEY,
                    matrix_id INTEGER,
                    row_index INTEGER,
                    column_index INTEGER,
                    value REAL
                );
                CREATE TABLE calculations (
                    id INTEGER PRIMARY KEY,
                    input_matrix_id INTEGER
                );
                INSERT INTO matrices VALUES (1, 'Первая'), (2, 'Вторая');
                INSERT INTO calculations VALUES (1, 1), (2, 2);
                INSERT INTO matrix_elements VALUES
                    (1, 1, 0, 0, 1), (2, 1, 0, 1, 2),
                    (3, 2, 0, 0, 2), (4, 2, 0, 1, 3);
                """
            )
            connection.commit()
            connection.close()

            first, second = load_sets_from_database(path)
            self.assertEqual(first["values"], {1, 2})
            self.assertEqual(second["values"], {2, 3})

            second, first = load_sets_from_database(path, (2, 1))
            self.assertEqual(second["name"], "Вторая")
            self.assertEqual(first["name"], "Первая")

    def test_rules_are_validated_before_use(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            for value in ([], [{"id": "R1"}], [self.rules[0], self.rules[0]]):
                path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_rules(path)

    def test_rules_can_be_saved_and_duplicate_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            save_rules(self.rules, path)
            self.assertEqual(load_rules(path), self.rules)
            with self.assertRaises(ValueError):
                add_rule(self.rules[0], path)

    def test_parser_rejects_empty_element_and_reads_decimal_comma(self):
        with self.assertRaises(ValueError):
            parse_value(" ")
        self.assertEqual(parse_value("2,5"), 2.5)
        self.assertEqual(parse_value("слово"), "слово")

    def test_database_errors_are_clear(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.db"
            with self.assertRaises(ValueError):
                load_sets_from_database(missing)

            path = Path(directory) / "empty.db"
            connection = sqlite3.connect(path)
            connection.executescript(
                """
                CREATE TABLE matrices (id INTEGER PRIMARY KEY, name TEXT);
                CREATE TABLE matrix_elements (
                    matrix_id INTEGER, row_index INTEGER, column_index INTEGER, value REAL
                );
                CREATE TABLE calculations (id INTEGER PRIMARY KEY, input_matrix_id INTEGER);
                INSERT INTO matrices VALUES (1, 'Одна');
                """
            )
            connection.commit()
            connection.close()
            with self.assertRaises(ValueError):
                load_sets_from_database(path)
            with self.assertRaises(ValueError):
                load_sets_from_database(path, (1,))
            with self.assertRaises(ValueError):
                load_sets_from_database(path, (1, 99))

    def test_formatting_and_result_output(self):
        self.assertEqual(format_set({2.5, 1.0}), "{1, 2.5}")
        result = run_expert_system(self.set_a, self.set_b, "common", self.rules)
        output = StringIO()
        with redirect_stdout(output):
            print_result(result)
            print_result({**result, "result": True})
        self.assertIn("Результат: {3}", output.getvalue())
        self.assertIn("Результат: True", output.getvalue())

    def test_goal_menu_accepts_only_known_choice(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(choose_goal(lambda _prompt: "2"), "common")
            with self.assertRaises(ValueError):
                choose_goal(lambda _prompt: "99")
        self.assertIn("Какой результат требуется", output.getvalue())

    def test_rule_is_added_through_console_questions(self):
        answers = iter(["R9", "copy_a", "difference_a", "Разность", "Проверка"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            save_rules(self.rules, path)
            with redirect_stdout(StringIO()):
                interactive_add_rule(path, lambda _prompt: next(answers))
            self.assertEqual(load_rules(path)[-1]["id"], "R9")

            empty_answers = iter(["", "copy_a", "difference_a", "Разность", "Проверка"])
            with self.assertRaises(ValueError):
                interactive_add_rule(path, lambda _prompt: next(empty_answers))

            bad_operation = iter(["R10", "x", "unknown", "Текст", "Текст"])
            with self.assertRaises(ValueError):
                interactive_add_rule(path, lambda _prompt: next(bad_operation))

    def test_main_supports_manual_database_and_error_scenarios(self):
        scenarios = [
            ["1", "1 2 3", "3 4", "2", "0"],
            ["2", "1", "0"],
            ["99", "0"],
        ]
        fake_database = (
            {"id": 1, "name": "A", "values": {1, 2}},
            {"id": 2, "name": "B", "values": {2, 3}},
        )
        for answers in scenarios:
            with patch("builtins.input", side_effect=answers), patch(
                "src.expert_system.load_sets_from_database", return_value=fake_database
            ), redirect_stdout(StringIO()) as output:
                main()
            self.assertIn("Экспертная система", output.getvalue())

    def test_main_opens_add_rule_menu(self):
        with patch("builtins.input", side_effect=["3", "0"]), patch(
            "src.expert_system.interactive_add_rule"
        ) as add, redirect_stdout(StringIO()):
            main()
        add.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
