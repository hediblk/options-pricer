import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from models.black_scholes import BlackScholesPricer
from models.monte_carlo import MonteCarloPricer


def _dollars(value):
    return f"${value:.3g}" if 0 < value < 0.0001 else f"${value:.4f}"


def _standard_error(option):
    return _dollars(option.SE) if option.can_estimate_error else "Unavailable"


def _precision_note(runs):
    plain = runs[0]
    if plain.T == 0 or plain.sigma == 0:
        st.caption("At expiry or with zero volatility the model payoff is deterministic.")
        return

    warnings = []
    for run in runs:
        samples = "pair averages" if run.antithetic else "paths"
        if not run.can_estimate_error:
            warnings.append(f"{run.method} sampling showed no payoff variation across "
                            f"{run.sample_count:,} {samples}.")
        elif run.positive_samples < 10:
            warnings.append(f"{run.method} sampling had positive payoffs in just "
                            f"{run.positive_samples} of {run.sample_count:,} {samples}.")
    if warnings:
        st.warning(" ".join(warnings) + " Rare payoffs can distort both estimates and standard "
                   "errors. Try more simulations.")
    elif len(runs) == 2:
        st.caption(f"The antithetic standard error is {runs[1].SE / plain.SE:.3g}× the plain "
                   "standard error. A smaller standard error can still come with a larger "
                   "price gap in a single run.")


def show_monte_carlo_tab(S, K, T, r, sigma, is_call, ticker):
    N = st.slider("Number of Simulations", value=200, min_value=100, max_value=10_000, step=10)
    compare = st.checkbox("Compare antithetic sampling")
    seed = st.number_input("Random seed", min_value=0, max_value=2**32 - 1, value=42) if compare else 42
    params = dict(S=S, K=K, T=T, r=r, sigma=sigma, call=is_call, ticker=ticker)
    paired = reference = None
    try:
        plain = MonteCarloPricer(**params, N=N, seed=seed)
        if compare:
            params["S"] = plain.S
            paired = MonteCarloPricer(**params, N=N, seed=seed, antithetic=True)
            reference = BlackScholesPricer(**params).price
    except ValueError as error:
        st.error(str(error))
        return

    kind = "call" if is_call else "put"
    runs = [plain, paired] if compare else [plain]
    if compare:
        st.metric(f"Black–Scholes European {kind}", _dollars(reference))
        st.table(pd.DataFrame({
            "Price": [_dollars(run.price) for run in runs],
            "Standard error": [_standard_error(run) for run in runs],
            "Absolute gap": [_dollars(abs(run.price - reference)) for run in runs],
        }, index=[run.method for run in runs]))
        st.caption(f"Both methods use {N:,} terminal paths. Antithetic sampling pairs the first "
                   f"{paired.sample_count:,} draws from the plain run with their opposites. Its "
                   "standard error uses the independent pair averages. The gap measures how far "
                   "each price per share is from Black–Scholes.")
    else:
        st.subheader(f"{kind.title()} Option Price: {_dollars(plain.price)}")
        st.write(f"**Standard Error:** {_standard_error(plain)}")
        st.code(plain)
    _precision_note(runs)

    if st.checkbox("Show Plots"):
        for plot in (
            lambda: plain.plot_convergence(comparison=paired, black_scholes_price=reference),
            plain.plot_histogram,
            plain.plot_paths,
        ):
            fig = plot()
            st.pyplot(fig)
            plt.close(fig)
