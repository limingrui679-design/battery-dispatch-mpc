import unittest
from comparisons.prior_days import ORDER, replay


def rows(day, panel, award):
    return [
        dict(
            zone="WEST",
            fee="1",
            date=f"2024-01-{day:02}",
            panel=panel,
            policy=p,
            net_usd="10" if p == award else "0",
        )
        for p in ORDER
    ]


class PriorDays(unittest.TestCase):
    def test_future_and_current_results_cannot_change_the_selected_controller(self):
        earlier = [r for d in range(1, 8) for r in rows(d, "reference96", "feedback")]
        for winner in ORDER:
            data = (
                earlier + rows(8, "followup", winner) + rows(9, "reference96", winner)
            )
            self.assertEqual(replay(reversed(data))[0]["selected"], "feedback")
        with self.assertRaises(ValueError):
            replay(earlier + rows(7, "followup", "feedback"))
