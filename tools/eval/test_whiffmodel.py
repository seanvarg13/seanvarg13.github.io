"""Check the cutoff, swing labels, hidden pitcher outcomes and small-sample fallback."""
import unittest
import pandas as pd
import numpy as np
import whiffmodel as w
from whiff_velocity import four_seam_delta, speed_ceiling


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


class TestVelocity(unittest.TestCase):
    def test_continuous_above_last_split(self):
        # Supply a rising miss rate on ordinary fastballs and no training
        # observations at the six test speeds. All six are from one arm.
        v = np.r_[np.tile([93., 98.], 2500), 100.2 - 1e-6, 100.2, 100.2 + 1e-6, 101., 102., 104.]
        ids = np.r_[np.repeat([1, 2], 2500), np.repeat(3, 6)]
        # 20% misses at 93 and 40% at 98, below the probability cap.
        y = np.r_[np.tile([1, 1, 0, 1, 0, 0, 0, 0, 0, 0], 500), np.zeros(6)]
        raw = np.full(len(v), .35)
        d = four_seam_delta(ids, v, y, raw, ceiling=100.2)
        extreme = four_seam_delta(ids, v, np.tile([0., 1.], len(v) // 2), raw, ceiling=100.2)
        self.assertLessEqual((raw + extreme).max(), 1.)
        self.assertLess(np.ptp(d[-6:-3]), 1e-5)
        self.assertTrue((np.diff(d[-3:]) > 0).all())
        self.assertTrue(((raw + d >= 0) & (raw + d <= 1)).all())
        y[-6:] = 1 - y[-6:]
        np.testing.assert_allclose(d[-6:], four_seam_delta(ids, v, y, raw, ceiling=100.2)[-6:])

    def test_no_peers_or_no_tracking(self):
        np.testing.assert_array_equal(four_seam_delta([1, 1, 1], [97, 100, 101], [0, 1, 0],
                                                      [.2, .2, .2], minimum=2), 0.)
        self.assertEqual(speed_ceiling(None, ["velo"]), 100.)
        self.assertEqual(four_seam_delta([1, 2, 3, 4], [np.nan, 95, 98, 102], [0, 1, 0, 0],
                                        [.2] * 4, minimum=2, ceiling=np.full(4, 100.))[0], 0.)

    def test_calibration_once_and_four_seams_only(self):
        d = pd.DataFrame(dict(pitcher=np.repeat([1, 2, 3], 12), type_key=["FF", "FF", "FF", "SL"] * 9,
                              velo=[95, 98, 103, 98] * 9, raw=.22, miss=[0, 1, 1, 0] * 9, ceiling=100.))
        old = w.calibrate(d.drop(columns="ceiling"), 3)
        new = w.calibrate(d, 3)
        ff = d.type_key.eq("FF")
        self.assertTrue((new[ff] != old[ff]).any())
        np.testing.assert_array_equal(new[~ff], old[~ff])
        d.loc[d.pitcher == 1, "miss"] = 0
        np.testing.assert_allclose(new[d.pitcher == 1], w.calibrate(d, 3)[d.pitcher == 1])
        d["miss"] = 0
        np.testing.assert_allclose(w.calibrate(d, 3), 0., atol=1e-12)


if __name__ == "__main__":
    unittest.main()
