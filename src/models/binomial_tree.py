import math
import numpy as np
from utils import fetch_stock_price


class BinomialTreePricer:
    """
    Binomial Tree model for pricing American call and put options
    Cox-Ross-Rubinstein (CRR) formulation is used for up and down factors.
    """

    def __init__(self, S=None, K=105, T=1, r=0.05, sigma=0.2, steps=100, call=True, ticker=None):
        self.S = S if S is not None else (fetch_stock_price(ticker) if ticker else 100)
        if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)) or steps < 1:
            raise ValueError("Steps must be a positive integer.")
        if not all(math.isfinite(x) for x in (self.S, K, T, r, sigma)):
            raise ValueError("Parameters must be finite.")
        if self.S <= 0 or K <= 0 or T < 0 or sigma < 0:
            raise ValueError("Prices must be positive. Maturity and volatility must be nonnegative.")

        self.K = K
        self.T = T
        self.r = r
        self.sigma = sigma
        self.steps = int(steps)
        self.call = call
        self.ticker = ticker
        self.dt = T / self.steps
        self.log_up = sigma * math.sqrt(self.dt)
        self.u = math.exp(self.log_up)
        self.d = 1 / self.u
        self.disc = math.exp(-r * self.dt)
        self.p = None
        if self.log_up:
            # Stable even when u and d are close enough to round to 1.
            self.p = math.expm1(r * self.dt + self.log_up) / math.expm1(2 * self.log_up)
            if not 0 <= self.p <= 1:
                raise ValueError(
                    f"These inputs require more than {math.floor(T * (r / sigma) ** 2)} tree steps. "
                    "Increase Steps, lower the rate or maturity, or increase volatility.")

        self.price = self.compute_price()

    @property
    def exercise_premium(self):
        return self.price - self.european_price

    def compute_price(self):
        direction = 1 if self.call else -1
        self.intrinsic = max(0.0, direction * (self.S - self.K))
        if self.p is None:
            # With a deterministic path the discounted payoff is monotone in time.
            def exercise_at(t):
                return max(0.0, direction * (self.S - self.K * math.exp(-self.r * t)))

            self.european_price = exercise_at(self.T)
            self.continuation = max(exercise_at(self.dt), self.european_price)
            return max(self.intrinsic, self.continuation)

        # The recombining tree has only 2N + 1 distinct price levels. Slice every
        # other level at each time step, keeping just the two current value rows.
        n = self.steps
        spots = self.S * np.exp(self.log_up * np.arange(-n, n + 1))
        exercise = np.maximum(direction * (spots - self.K), 0)
        values = np.stack((exercise[::2], exercise[::2]))
        for i in range(n - 1, -1, -1):
            values = self.disc * (self.p * values[:, 1:] + (1 - self.p) * values[:, :-1])
            if i == 0:
                self.continuation = float(values[0, 0])
            # Only the American row may exercise before expiry.
            np.maximum(values[0], exercise[n - i:n + i + 1:2], out=values[0])

        self.european_price = float(values[1, 0])
        return float(values[0, 0])

    def __repr__(self):
        if self.ticker:
            return (f"{self.ticker} ({self.T:<.2f}y) {self.K:<.2f} {'Call' if self.call else 'Put'}: ${self.price:.2f}")

        return (f"BinomialTreePricer(S={self.S:<.2f}, K={self.K:<.2f}, T={self.T:<.2f}, r={self.r:<.2f}, sigma={self.sigma:<.2f}, {'Call' if self.call else 'Put'}) = ${self.price:.2f}")
