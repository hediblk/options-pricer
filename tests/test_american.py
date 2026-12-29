import math
import unittest

import numpy as np

from models.binomial_tree import BinomialTreePricer
from models.black_scholes import BlackScholesPricer


class AmericanOptions(unittest.TestCase):
    def test_one_step_put_can_be_worth_exercising_now(self):
        option = BinomialTreePricer(S=50, K=100, sigma=0.2, r=0.05, steps=1, call=False)
        self.assertEqual(option.price, 50)
        self.assertAlmostEqual(option.european_price, 100 * math.exp(-0.05) - 50)
        self.assertEqual(option.european_price, option.continuation)
        self.assertAlmostEqual(option.exercise_premium, 100 * (1 - math.exp(-0.05)))

    def test_waiting_can_be_optimal_even_with_an_exercise_premium(self):
        option = BinomialTreePricer(S=100, K=105, steps=2000, call=False)
        self.assertAlmostEqual(option.price, 8.740831006781198, places=9)
        self.assertEqual(option.price, option.continuation)
        self.assertGreater(option.continuation, option.intrinsic)
        self.assertGreater(option.exercise_premium, 0)
        european = BlackScholesPricer(S=100, K=105, call=False)
        self.assertAlmostEqual(option.european_price, european.price, delta=0.003)

    def test_call_without_dividends_has_no_premium_at_positive_rates(self):
        for steps in (1, 21, 500):
            option = BinomialTreePricer(105, 98, steps=steps)
            self.assertAlmostEqual(option.exercise_premium, 0, places=10)
            self.assertGreater(option.continuation, option.intrinsic)

    def test_put_call_parity_on_the_same_tree(self):
        for rate in (-0.03, 0, 0.1):
            call = BinomialTreePricer(105, 100, 0.5, rate, steps=51)
            put = BinomialTreePricer(105, 100, 0.5, rate, steps=51, call=False)
            self.assertAlmostEqual(call.european_price - put.european_price,
                                   105 - 100 * math.exp(-0.5 * rate))
            for option in (call, put):
                self.assertGreaterEqual(option.price, option.european_price)
                self.assertEqual(option.price, max(option.intrinsic, option.continuation))

    def test_zero_time_and_known_price_paths(self):
        for call, intrinsic in [(True, 0), (False, 5)]:
            expired = BinomialTreePricer(T=0, call=call)
            self.assertEqual(expired.price, intrinsic)
            self.assertEqual(expired.exercise_premium, 0)
        put = BinomialTreePricer(80, 100, sigma=0, steps=2, call=False)
        self.assertEqual(put.price, 20)
        self.assertAlmostEqual(put.continuation, 100 * math.exp(-0.025) - 80)
        call = BinomialTreePricer(100, 80, sigma=0, r=-0.01)
        self.assertEqual(call.price, 20)
        self.assertAlmostEqual(call.european_price, 100 - 80 * math.exp(0.01))

    def test_four_step_first_exercise_distribution_and_price(self):
        for call, rate in ((False, 0.05), (True, -0.05)):
            with self.subTest(call=call):
                option = BinomialTreePricer(100, 100, r=rate, steps=4, call=call, track_exercise=True)
                # A put stops on DD at step 2 and UDD or DUD at step 3.
                # DDD has already stopped. For a negative-rate call, swap U and D.
                up, down = math.exp(0.1), math.exp(-0.1)
                p = (math.exp(rate / 4) - down) / (up - down)
                q, move = (p, up) if call else (1 - p, down)
                np.testing.assert_allclose(option.exercise_boundary,
                                           [np.nan, np.nan, 100 * move ** 2, 100 * move])
                np.testing.assert_allclose(option.first_exercise_probability,
                                           [0, 0, q ** 2, 2 * q ** 2 * (1 - q)])
                # Remaining paths expire worthless, so these two payments price the contract.
                price = (q ** 2 * math.exp(-rate / 2) * abs(100 * move ** 2 - 100)
                         + 2 * q ** 2 * (1 - q) * math.exp(-3 * rate / 4) * abs(100 * move - 100))
                self.assertAlmostEqual(option.price, price)

    def test_tracking_preserves_both_quotes_and_continuation(self):
        basic = BinomialTreePricer(100, 105, steps=2000, call=False)
        self.assertIsNone(basic.exercise_boundary)
        self.assertIsNone(basic.first_exercise_probability)
        tracked = BinomialTreePricer(100, 105, steps=2000, call=False, track_exercise=True)
        self.assertEqual(tracked.price, basic.price)
        self.assertEqual(tracked.european_price, basic.european_price)
        self.assertEqual(tracked.continuation, basic.continuation)
        self.assertAlmostEqual(tracked.first_exercise_probability.sum(), 0.60, delta=0.005)

    def test_no_exercise_when_waiting_dominates_or_ties(self):
        for call, rate in ((True, 0.05), (True, 0), (False, 0), (False, -0.05)):
            with self.subTest(call=call, rate=rate):
                option = BinomialTreePricer(200 if call else 50, 100, r=rate, call=call,
                                            track_exercise=True)
                self.assertTrue(np.isnan(option.exercise_boundary).all())
                self.assertEqual(option.first_exercise_probability.sum(), 0)

    def test_one_step_indifference_waits_despite_payoff_rounding(self):
        # Solve K - S = exp(-r) * (1 - p) * (K - S * d) for the put strike.
        up, down = math.exp(0.2), math.exp(-0.2)
        weight = math.exp(-0.01) * (up - math.exp(0.01)) / (up - down)
        strike = 100 * (1 - weight * down) / (1 - weight)
        option = BinomialTreePricer(100, strike, r=0.01, steps=1, call=False, track_exercise=True)
        self.assertAlmostEqual(option.intrinsic, option.continuation)
        self.assertTrue(math.isnan(option.exercise_boundary[0]))
        self.assertEqual(option.first_exercise_probability[0], 0)

    def test_immediate_exercise_removes_all_later_probability(self):
        option = BinomialTreePricer(50, 100, steps=10, call=False, track_exercise=True)
        self.assertEqual(option.exercise_boundary[0], 50)
        np.testing.assert_array_equal(option.first_exercise_probability, [1] + [0] * 9)

    def test_exercise_tracking_on_expired_and_single_path_trees(self):
        expired = BinomialTreePricer(T=0, call=False, track_exercise=True)
        self.assertEqual(expired.exercise_boundary.size, 0)
        self.assertEqual(expired.first_exercise_probability.size, 0)

        # At 169 steps, |r| = sigma * sqrt(steps) with sigma = 0.01.
        # Only the all-up (positive rate) or all-down path has positive mass.
        for sigma, rate, spot, p in ((0, 0.13, 90, None), (0.01, 0.13, 90, 1), (0.01, -0.13, 110, 0)):
            with self.subTest(sigma=sigma, rate=rate):
                option = BinomialTreePricer(spot, 100, r=rate, sigma=sigma, steps=169,
                                            call=rate < 0, track_exercise=True)
                self.assertEqual(option.p, p)
                self.assertEqual(option.price, 10)
                self.assertAlmostEqual(option.exercise_boundary[1], spot * math.exp(rate / 169))
                self.assertTrue(math.isnan(option.exercise_boundary[-1]))
                self.assertEqual(option.first_exercise_probability[0], 1)
                self.assertEqual(option.first_exercise_probability.sum(), 1)

    def test_invalid_inputs(self):
        for args in ({"S": math.nan}, {"K": 0}, {"sigma": -1}, {"sigma": 1e-200}, {"T": -1},
                     {"r": math.inf}, {"steps": 0}, {"steps": True}, {"steps": 2.5}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                BinomialTreePricer(**args)
        with self.assertRaisesRegex(ValueError, "tree steps"):
            BinomialTreePricer(r=0.2, sigma=0.01, steps=100)
        with self.assertRaisesRegex(ValueError, "at least 49 tree steps"):
            BinomialTreePricer(r=0.07, sigma=0.01, steps=48)
        self.assertEqual(BinomialTreePricer(r=0.07, sigma=0.01, steps=49).p, 1)
