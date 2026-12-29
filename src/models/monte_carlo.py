import math

import numpy as np
import matplotlib.pyplot as plt
from utils import fetch_stock_price, get_num_days_from_T


class MonteCarloPricer:
    """
    Monte Carlo simulation for European call and put options.

    N counts terminal paths. With antithetic=True, consecutive paths use
    opposite shocks and each pair contributes one independent observation.
    SE is the estimated standard error of the discounted sample mean.
    A zero sample SE during a stochastic run can mean rare payoffs were missed.
    """

    def __init__(self, S=None, K=105, T=1, r=0.05, sigma=0.2, N=1000, call=True, ticker=None, seed=None,
                 *, antithetic=False):
        self.S = S if S is not None else (fetch_stock_price(ticker) if ticker else 100)
        if not all(math.isfinite(x) for x in (self.S, K, T, r, sigma)):
            raise ValueError("Parameters must be finite.")
        if self.S <= 0 or K <= 0 or T < 0 or sigma < 0:
            raise ValueError("Prices must be positive. Maturity and volatility must be nonnegative.")
        if isinstance(N, bool) or not isinstance(N, (int, np.integer)) or N < 2:
            raise ValueError("N must be an integer of at least 2 to estimate the standard error.")
        if antithetic and (N < 4 or N % 2):
            raise ValueError("Antithetic sampling needs an even N of at least 4 for two independent pairs.")
        self.rng = np.random.default_rng(seed)

        self.K = K
        self.T = T
        self.r = r
        self.sigma = sigma
        self.N = int(N)
        self.antithetic = antithetic
        self.sample_count = self.N // 2 if antithetic else self.N
        self.call = call
        self.ticker = ticker

        self.run_simulation()

    @property
    def method(self):
        return "Antithetic" if self.antithetic else "Plain"

    @property
    def can_estimate_error(self):
        return self.SE > 0 or self.T == 0 or self.sigma == 0

    def _sample_payoffs(self):
        direction = 1 if self.call else -1
        payoffs = np.maximum(direction * (self.S_T - self.K), 0)
        if self.antithetic:
            # The two payoffs within a pair are correlated. Only their means
            # are independent across pairs, including in the convergence plot.
            return payoffs.reshape(-1, 2).mean(axis=1)
        return payoffs

    def run_simulation(self):
        Z = self.rng.standard_normal(self.sample_count)
        if self.antithetic:
            Z = np.column_stack((Z, -Z)).ravel()

        self.S_T = self.S * np.exp((self.r - 0.5 * self.sigma**2) * self.T + self.sigma * np.sqrt(self.T) * Z)
        payoffs = self._sample_payoffs()
        self.positive_samples = np.count_nonzero(payoffs)
        discount = np.exp(-self.r * self.T)
        self.price = discount * payoffs.mean()
        # Avoid spurious variation from rounding the mean of a constant sample.
        self.SE = 0.0 if np.ptp(payoffs) == 0 else float(
            discount * payoffs.std(ddof=1) / np.sqrt(self.sample_count))
        return self.price, self.SE

    def plot_histogram(self, bins=50):
        fig, ax = plt.subplots()
        ax.hist(self.S_T, bins=bins, edgecolor='black', alpha=0.7)
        ax.set_title(f'{self.method} sampling · {self.N:,} terminal prices at T={self.T:.2f}y')
        ax.set_xlabel('Asset Price at Maturity')
        ax.set_ylabel('Frequency')
        ax.grid(True)
        fig.tight_layout()
        return fig

    def _plot_estimates(self, ax):
        counts = np.arange(1, self.sample_count + 1)
        estimates = np.exp(-self.r * self.T) * np.cumsum(self._sample_payoffs()) / counts
        paths = 2 * counts if self.antithetic else counts
        ax.plot(paths, estimates, label=self.method)

    def plot_convergence(self, *, comparison=None, black_scholes_price=None):
        fig, ax = plt.subplots()
        self._plot_estimates(ax)
        if comparison is not None:
            comparison._plot_estimates(ax)
        if black_scholes_price is not None:
            ax.axhline(black_scholes_price, color='black', ls='--', label='Black–Scholes')
        ax.legend()
        ax.set_title('Running European option price')
        ax.set_xlabel('Terminal paths per method')
        ax.set_ylabel('Estimated price per share ($)')
        ax.grid(True)
        fig.tight_layout()
        return fig

    def plot_paths(self, num_paths=50):
        time_steps = max(1, get_num_days_from_T(self.T))
        dt = self.T / time_steps
        paths = np.zeros((num_paths, time_steps + 1))
        paths[:, 0] = self.S

        for t in range(1, time_steps + 1):
            Z = self.rng.standard_normal(num_paths)
            paths[:, t] = paths[:, t - 1] * np.exp((self.r - 0.5 * self.sigma**2) * dt + self.sigma * np.sqrt(dt) * Z)

        fig, ax = plt.subplots()

        for i in range(num_paths):
            ax.plot(paths[i], lw=1)
        
        ax.plot(paths.mean(axis=0), color='red', lw=3, label='Average Path')
        ax.legend()

        ax.set_title(f'Illustrative paths ({num_paths} separate simulations)')
        ax.set_xlabel('Time Steps')
        ax.set_ylabel('Asset Price')
        ax.grid(True)
        fig.tight_layout()
        return fig

    def __repr__(self):
        mode = ", antithetic=True" if self.antithetic else ""
        kind = "Call" if self.call else "Put"
        if self.ticker:
            contract = f"{self.ticker} ({self.T:.2f}y) {self.K:.2f} {kind} (MC{mode}):"
        else:
            contract = (f"MonteCarloPricer(S={self.S:.2f}, K={self.K:.2f}, T={self.T:.2f}, "
                        f"r={self.r:.2f}, sigma={self.sigma:.2f}, N={self.N}{mode}, {kind}) -->")
        error = f"{self.SE:.2f}" if self.can_estimate_error else "unavailable"
        return f"{contract} ${self.price:.2f}, SE: {error}"
