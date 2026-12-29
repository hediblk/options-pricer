import math
import numpy as np
from utils import fetch_stock_price


class BinomialTreePricer:
    """
    Binomial Tree model for pricing American call and put options
    Cox-Ross-Rubinstein (CRR) formulation is used for up and down factors.

    With track_exercise=True, exercise_boundary gives the highest put or lowest
    call spot where exercise beats continuation at each step before expiry,
    starting at zero. Missing boundaries are NaN. first_exercise_probability
    gives the risk-neutral mass first exercising at each step. Ties wait.
    Both arrays are empty at expiry and None when tracking is off.
    """

    def __init__(self, S=None, K=105, T=1, r=0.05, sigma=0.2, steps=100, call=True, ticker=None,
                 *, track_exercise=False):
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
        self.track_exercise = track_exercise
        self.dt = T / self.steps
        self.log_up = sigma * math.sqrt(self.dt)
        self.u = math.exp(self.log_up)
        self.d = 1 / self.u
        self.disc = math.exp(-r * self.dt)
        self.p = self._up_probability()
        self.price = self.compute_price()

    def _up_probability(self):
        if not self.log_up:
            return None
        # CRR requires d <= exp(r * dt) <= u. Near an integer threshold,
        # rounding can otherwise reject a valid grid or create a phantom path.
        ratio = abs(self.r) * math.sqrt(self.T) / self.sigma
        minimum = ratio * ratio
        if not math.isfinite(minimum):
            raise ValueError("The required number of tree steps exceeds the model's range. Increase volatility.")
        if math.isclose(minimum, round(minimum), rel_tol=8 * math.ulp(1.0)):
            minimum = round(minimum)
        if self.steps < minimum:
            raise ValueError(
                f"These inputs require at least {math.ceil(minimum)} tree steps. "
                "Increase Steps, reduce the absolute rate or maturity, or increase volatility.")
        if self.steps == minimum:
            return 1.0 if self.r > 0 else 0.0
        # Stable even when u and d are close enough to round to 1.
        return math.expm1(self.r * self.dt + self.log_up) / math.expm1(2 * self.log_up)

    @property
    def exercise_premium(self):
        return self.price - self.european_price

    def compute_price(self):
        direction = 1 if self.call else -1
        self.intrinsic = max(0.0, direction * (self.S - self.K))
        self.exercise_boundary = self.first_exercise_probability = None
        # A few ulps of cancellation in the payoff must not trigger exercise.
        tie_tolerance = 8 * math.ulp(self.K)
        if self.track_exercise:
            count = self.steps if self.T else 0
            self.exercise_boundary = np.full(count, np.nan)
            self.first_exercise_probability = np.zeros(count)

        if self.p in (None, 0.0, 1.0):
            # With a deterministic path the discounted payoff is monotone in time.
            def exercise_at(t):
                return max(0.0, direction * (self.S - self.K * math.exp(-self.r * t)))

            self.european_price = exercise_at(self.T)
            self.continuation = max(exercise_at(self.dt), self.european_price)
            if self.track_exercise and self.intrinsic > self.continuation + tie_tolerance:
                path = self.S * np.exp(self.r * self.dt * np.arange(self.steps))
                self.exercise_boundary[:] = np.where(direction * (path - self.K) > 0, path, np.nan)
                self.first_exercise_probability[0] = 1.0
            return max(self.intrinsic, self.continuation)

        # The recombining tree has only 2N + 1 distinct price levels. Slice every
        # other level at each time step, keeping just the two current value rows.
        n = self.steps
        spots = self.S * np.exp(self.log_up * np.arange(-n, n + 1))
        exercise = np.maximum(direction * (spots - self.K), 0)
        values = np.stack((exercise[::2], exercise[::2]))
        # Without dividends, calls at nonnegative rates and puts at nonpositive
        # rates never benefit from early exercise.
        track = self.track_exercise and direction * self.r < 0
        if track:
            limits = np.full(n, -1, dtype=int)
        for i in range(n - 1, -1, -1):
            values = self.disc * (self.p * values[:, 1:] + (1 - self.p) * values[:, :-1])
            if i == 0:
                self.continuation = float(values[0, 0])
            # Only the American row may exercise before expiry.
            payoff = exercise[n - i:n + i + 1:2]
            if track:
                stop = np.flatnonzero(payoff > values[0] + tie_tolerance)
                if stop.size:
                    j = stop[0] if self.call else stop[-1]
                    limits[i] = j
                    self.exercise_boundary[i] = spots[n - i + 2 * j]
            np.maximum(values[0], payoff, out=values[0])

        if track:
            self._first_exercise_probabilities(limits)
        self.european_price = float(values[1, 0])
        return float(values[0, 0])

    def _first_exercise_probabilities(self, limits):
        # Propagate only unexercised paths. Vanilla exercise regions are
        # contiguous, so one boundary index per step suffices for this pass.
        if limits[0] >= 0:
            self.first_exercise_probability[0] = 1.0
            return
        live = np.array([1.0])
        moves = np.array([1 - self.p, self.p])
        for i, j in enumerate(limits[1:], start=1):
            live = np.convolve(live, moves)
            if j >= 0:
                region = slice(j, None) if self.call else slice(None, j + 1)
                self.first_exercise_probability[i] = live[region].sum()
                live[region] = 0

    def __repr__(self):
        if self.ticker:
            return (f"{self.ticker} ({self.T:<.2f}y) {self.K:<.2f} {'Call' if self.call else 'Put'}: ${self.price:.2f}")

        return (f"BinomialTreePricer(S={self.S:<.2f}, K={self.K:<.2f}, T={self.T:<.2f}, r={self.r:<.2f}, sigma={self.sigma:<.2f}, {'Call' if self.call else 'Put'}) = ${self.price:.2f}")
