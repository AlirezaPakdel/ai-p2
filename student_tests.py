import copy
import json
from pathlib import Path
import unittest

from submission import (
    accept_move,
    build_domains,
    choose_neighbor,
    evaluate,
    evaluate_move,
    forward_check,
    hill_step,
    repair_sequence,
    solve,
)


def make_instance(b_allowed_slots):
    return {
        "num_slots": 2,
        "rooms": [
            {
                "id": "R1",
                "capacity": 10,
                "features": [],
                "available_slots": [1, 2]
            }
        ],
        "instructors": [
            {"id": "I_A", "available_slots": [1, 2]},
            {"id": "I_B", "available_slots": b_allowed_slots}
        ],
        "exams": [
            {
                "id": "A",
                "students": 1,
                "duration": 1,
                "instructor": "I_A",
                "groups": [],
                "required_features": [],
                "allowed_slots": [1, 2]
            },
            {
                "id": "B",
                "students": 1,
                "duration": 1,
                "instructor": "I_B",
                "groups": [],
                "required_features": [],
                "allowed_slots": b_allowed_slots
            }
        ],
        "original_schedule": {
            "A": [2, "R1"],
            "B": [1, "R1"]
        },
        "closures": [],
        "min_gaps": [],
        "precedence": []
    }


class TestCSPPersonalTests(unittest.TestCase):

    # موضوع اول: بازیابی دامنه‌ها

    def test_forward_check_keeps_parent_domains_independent(self):
        instance = make_instance([1, 2])

        domains = build_domains(instance)
        original_domains = copy.deepcopy(domains)

        assignment = {"A": [1, "R1"]}

        new_domains = forward_check(
            instance, assignment, domains, "A"
        )

        self.assertIsNotNone(new_domains)
        self.assertEqual(new_domains["A"], [[1, "R1"]])
        self.assertEqual(new_domains["B"], [[2, "R1"]])
        self.assertEqual(domains, original_domains)

        new_domains["B"].append([99, "R1"])

        self.assertEqual(domains, original_domains)

    def test_backtracking_recovers_after_forward_check_empties_domain(self):
        instance = make_instance([1])

        result = solve(instance, "bt_fc", {"trace": True})

        self.assertEqual(result["status"], "SOLVED")

        self.assertEqual(result["assignment"], {
            "A": [2, "R1"],
            "B": [1, "R1"]
        })

        self.assertEqual(
            result["metrics"]["hard_violations"], 0
        )

        trace = result["trace"]

        failed_forward_check = next(
            i for i, event in enumerate(trace)
            if event["event"] == "forward_check"
            and event["exam"] == "A"
            and event["after"] is None
        )

        undo_a = next(
            i for i, event in enumerate(trace)
            if event["event"] == "undo"
            and event["exam"] == "A"
        )

        second_assignment_a = next(
            i for i, event in enumerate(trace)
            if event["event"] == "assign"
            and event["exam"] == "A"
            and event["value"] == [2, "R1"]
        )

        self.assertLess(failed_forward_check, undo_a)
        self.assertLess(undo_a, second_assignment_a)

        self.assertEqual(result["stats"]["pruned_values"], 1)


class TestLocalSearchPersonalTests(unittest.TestCase):

    # موضوع دوم: هزینه یک حرکت

    def test_evaluate_move_matches_full_evaluation(self):
        instance = make_instance([1, 2])

        state = {
            "A": [1, "R1"],
            "B": [1, "R1"]
        }

        target = {
            "A": [2, "R1"],
            "B": [1, "R1"]
        }

        current_metrics = evaluate(instance, state)

        actual = evaluate_move(
            instance,
            state,
            "A",
            target["A"],
            current_metrics
        )

        self.assertEqual(actual, evaluate(instance, target))

    def test_evaluate_move_preserves_state_and_rejects_invalid_value(self):
        instance = make_instance([1, 2])

        state = {
            "A": [1, "R1"],
            "B": [1, "R1"]
        }

        before = copy.deepcopy(state)
        metrics = evaluate(instance, state)

        evaluate_move(
            instance,
            state,
            "A",
            [2, "R1"],
            metrics
        )

        self.assertEqual(state, before)

        with self.assertRaises(ValueError):
            evaluate_move(
                instance,
                state,
                "A",
                [9, "R1"],
                metrics
            )


class TestHillClimbingPersonalTests(unittest.TestCase):

    # موضوع سوم: جست‌وجوی محلی

    def test_hill_step_returns_a_strict_improvement(self):
        instance = make_instance([1, 2])

        state = {
            "A": [1, "R1"],
            "B": [1, "R1"]
        }

        candidate = hill_step(instance, state)

        self.assertIsNotNone(candidate)

        self.assertLess(
            evaluate(instance, candidate)["cost"],
            evaluate(instance, state)["cost"]
        )

    def test_choose_neighbor_returns_none_without_random_draw(self):
        instance = make_instance([1])

        instance["exams"][0]["allowed_slots"] = [2]
        instance["instructors"][0]["available_slots"] = [2]

        state = {
            "A": [2, "R1"],
            "B": [1, "R1"]
        }

        class NoRandomDraw:
            def randrange(self, count):
                raise AssertionError(
                    "randrange must not be called"
                )

        self.assertIsNone(
            choose_neighbor(instance, state, NoRandomDraw())
        )


class TestRepairSequencePersonalTests(unittest.TestCase):

    # موضوع چهارم: ترمیم پیاپی

    def test_repair_sequence_reuses_last_successful_timetable(self):
        root = Path(__file__).resolve().parent

        instance = json.loads(
            (
                root / "support" / "instances" /
                "01_tutorial.json"
            ).read_text(encoding="utf-8")
        )

        result = repair_sequence(
            instance,
            [[]],
            {"max_evaluations": 40}
        )

        self.assertEqual(result["completed_stages"], 2)

        first, second = result["stages"]

        self.assertEqual(
            second["before"],
            first["assignment"]
        )

        self.assertEqual(
            second["closures"],
            first["closures"]
        )

        self.assertEqual(
            result["final_assignment"],
            second["assignment"]
        )

    def test_repair_sequence_stops_after_failed_stage(self):
        root = Path(__file__).resolve().parent

        scenario_path = (
            root / "support" / "scenarios" /
            "02_failure.json"
        )

        scenario = json.loads(
            scenario_path.read_text(encoding="utf-8")
        )

        instance_path = (
            scenario_path.parent / scenario["instance"]
        )

        instance = json.loads(
            instance_path.read_text(encoding="utf-8")
        )

        result = repair_sequence(
            instance,
            scenario["closure_batches"],
            scenario["config"]
        )

        self.assertEqual(result["status"], "UNSAT")
        self.assertEqual(result["completed_stages"], 1)
        self.assertEqual(len(result["stages"]), 2)

        self.assertEqual(
            result["final_assignment"],
            result["stages"][0]["assignment"]
        )

        self.assertIsNone(
            result["stages"][1]["hill_climbing"]
        )

        self.assertIsNone(
            result["stages"][1]["simulated_annealing"]
        )


if __name__ == "__main__":
    unittest.main()