import copy
import unittest

from submission import build_domains, forward_check, solve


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

    def test_forward_check_keeps_parent_domains_independent(self):
        instance = make_instance([1, 2])
        domains = build_domains(instance)
        original_domains = copy.deepcopy(domains)

        assignment = {"A": [1, "R1"]}
        new_domains = forward_check(instance, assignment, domains, "A")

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
        self.assertEqual(result["metrics"]["hard_violations"], 0)

        trace = result["trace"]
        failed_forward_check = next(
            i for i, event in enumerate(trace)
            if event["event"] == "forward_check"
            and event["exam"] == "A"
            and event["after"] is None
        )
        undo_a = next(
            i for i, event in enumerate(trace)
            if event["event"] == "undo" and event["exam"] == "A"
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


if __name__ == "__main__":
    unittest.main()
