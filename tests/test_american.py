import math
import unittest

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

    def test_invalid_inputs(self):
        for args in ({"S": math.nan}, {"K": 0}, {"sigma": -1}, {"T": -1},
                     {"r": math.inf}, {"steps": 0}, {"steps": True}, {"steps": 2.5}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                BinomialTreePricer(**args)
        with self.assertRaisesRegex(ValueError, "tree steps"):
            BinomialTreePricer(r=0.2, sigma=0.01, steps=100)
