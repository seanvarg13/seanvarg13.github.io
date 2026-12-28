"""Check the cutoff, swing labels, hidden pitcher outcomes and small-sample fallback."""
import unittest
import pandas as pd
import numpy as np
import whiffmodel as w


class TestWhiff(unittest.TestCase):
    def test_snapshot(self):
        self.assertEqual(w.prior_years(2026, [2023, 2024, 2025, 2026, 2027]), [2024, 2025])
        self.assertEqual(w.prior_years(2015, [2015, 2016]), [])
        with self.assertRaises(ValueError):
            w.run({2015: None}, 2015)
        d = pd.DataFrame(dict(game_date=["2025-04-01", "2026-05-01", "2026-05-02", "2026-03-15"],
                              game_type=["R", "R", "R", "S"]))
        self.assertEqual(w.snapshot(d, 2026, "2026-05-01").game_date.tolist(), ["2026-05-01"])

    def test_swings(self):
        d = pd.DataFrame(dict(description=["swinging_strike", "missed_bunt", "foul_bunt", "foul_tip",
                                          "hit_into_play", "ball", "foul", "bunt_foul_tip", "swinging_strike"]))
        d = d.assign(pitch_type="FF", pitcher=1, game_date="2026-05-01", release_speed=94.,
                     pfx_z=1., pfx_x=.2, p_throws="R", stand="L")
        d.loc[8, "release_speed"] = np.nan
        self.assertEqual(w.features(d).miss.tolist(), [True, True, False, False])

    def test_peers_only(self):
        d = pd.DataFrame(dict(pitcher=[1, 1, 2, 2, 3], type_key=["FF", "SL", "FF", "FF", "SL"],
                              miss=[1, 1, 0, 1, 0], raw=[.25] * 5))
        p = w.calibrate(d, minimum=2)
        self.assertAlmostEqual(p.iloc[0], .5)
        self.assertAlmostEqual(p.iloc[1], 1/3)
        d.loc[d.pitcher == 1, "miss"] = 0
        np.testing.assert_allclose(w.calibrate(d, 2).iloc[:2], p.iloc[:2])
        np.testing.assert_allclose(w.calibrate(d.iloc[:2], 2), [.25, .25])


if __name__ == "__main__":
    unittest.main()
