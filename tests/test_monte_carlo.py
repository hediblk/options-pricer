import math
from statistics import mean, stdev
import unittest

import matplotlib.pyplot as plt
import numpy as np

from models.black_scholes import BlackScholesPricer
from models.monte_carlo import MonteCarloPricer


class MonteCarlo(unittest.TestCase):
    def test_seeded_plain_prices_are_unchanged(self):
        for call, price, error in ((True, 6.644036875743382, 0.8280200722983571),
                                   (False, 7.5552837228590874, 0.6555768632330411)):
            option = MonteCarloPricer(N=200, seed=42, call=call)
            self.assertEqual(option.sample_count, 200)
            self.assertAlmostEqual(option.price, price, places=12)
            self.assertAlmostEqual(option.SE, error, places=12)
        self.assertEqual(MonteCarloPricer(N=3, seed=42).S_T.size, 3)

    def test_discounted_price_and_standard_error_use_independent_pairs(self):
        shocks = np.random.default_rng(18).standard_normal(6)
        for call in (True, False):
            option = MonteCarloPricer(99, 101, 0.75, -0.015, 0.23, N=12,
                                      seed=18, call=call, antithetic=True)
            terminal = []
            averages = []
            for z in shocks:
                prices = [99 * math.exp((-0.015 - 0.23**2 / 2) * 0.75 + 0.23 * math.sqrt(0.75) * x)
                          for x in (z, -z)]
                terminal.extend(prices)
                averages.append(mean(max(p - 101 if call else 101 - p, 0) for p in prices))
            discount = math.exp(0.015 * 0.75)
            np.testing.assert_allclose(option.S_T, terminal)
            self.assertEqual(option.sample_count, 6)
            self.assertAlmostEqual(option.price, discount * mean(averages))
            self.assertAlmostEqual(option.SE, discount * stdev(averages) / math.sqrt(6))

    def test_same_seed_reproduces_pairs_and_reruns_refresh_results(self):
        first = MonteCarloPricer(N=12, seed=18, antithetic=True)
        second = MonteCarloPricer(N=12, seed=18, antithetic=True)
        plain = MonteCarloPricer(N=12, seed=18)
        np.testing.assert_array_equal(first.S_T[::2], plain.S_T[:6])
        np.testing.assert_array_equal(first.S_T, second.S_T)
        original = first.price
        self.assertEqual(first.run_simulation(), second.run_simulation())
        self.assertNotEqual(first.price, original)
        np.testing.assert_array_equal(first.S_T, second.S_T)

    def test_expiry_and_zero_volatility_have_zero_error(self):
        for args in (dict(T=0, call=False), dict(S=130, sigma=0), dict(sigma=0, r=-0.03, call=False)):
            for paired in (True, False):
                option = MonteCarloPricer(**args, N=200, seed=42, antithetic=paired)
                self.assertAlmostEqual(option.price, BlackScholesPricer(**args).price)
                self.assertEqual(option.SE, 0)
                self.assertTrue(option.can_estimate_error)

    def test_missing_a_rare_payoff_does_not_establish_zero_uncertainty(self):
        self.assertGreater(BlackScholesPricer(K=200).price, 0)
        for paired in (True, False):
            option = MonteCarloPricer(K=200, N=200, seed=42, antithetic=paired)
            self.assertEqual(option.positive_samples, 0)
            self.assertEqual(option.price, 0)
            self.assertFalse(option.can_estimate_error)
            self.assertIn("unavailable", repr(option))

    def test_convergence_tracks_actual_path_counts_and_complete_pairs(self):
        plain = MonteCarloPricer(N=12, call=False, seed=3)
        paired = MonteCarloPricer(N=12, call=False, seed=3, antithetic=True)
        price = BlackScholesPricer(call=False).price
        figure = plain.plot_convergence(comparison=paired, black_scholes_price=price)
        self.addCleanup(plt.close, figure)
        lines = figure.axes[0].lines
        for option, line, stride in ((plain, lines[0], 1), (paired, lines[1], 2)):
            counts = np.arange(stride, 13, stride)
            np.testing.assert_array_equal(line.get_xdata(), counts)
            payoffs = np.maximum(105 - option.S_T, 0)
            np.testing.assert_allclose(line.get_ydata(),
                                       [math.exp(-0.05) * payoffs[:n].mean() for n in counts])
            self.assertAlmostEqual(line.get_ydata()[-1], option.price)
        np.testing.assert_allclose(lines[2].get_ydata(), price)

    def test_invalid_parameters_and_incomplete_budgets(self):
        for args in (dict(N=0), dict(N=1), dict(N=True), dict(N=2.5), dict(K=0), dict(S=-5),
                     dict(T=-1), dict(sigma=-0.2), dict(r=math.inf), dict(S=math.nan)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                MonteCarloPricer(**args)
        for n in (2, 3, 7):
            with self.assertRaisesRegex(ValueError, "even N of at least 4"):
                MonteCarloPricer(N=n, antithetic=True)
        self.assertEqual(MonteCarloPricer(N=4, seed=3, antithetic=True).sample_count, 2)
