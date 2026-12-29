import numpy as np
import streamlit as st
from models.binomial_tree import BinomialTreePricer


def show_exercise_boundary(option):
    steps = np.flatnonzero(np.isfinite(option.exercise_boundary))
    first = option.first_exercise_probability
    probability = first.sum()
    display = "<0.01%" if steps.size and probability < 0.0001 else f"{probability:.2%}"
    st.metric("Risk-neutral probability of early exercise", display)
    if not steps.size:
        if option.call and option.r >= 0:
            st.caption("With no dividends and nonnegative interest rates, a call gains nothing "
                       "from early exercise.")
        else:
            st.caption("Waiting is at least as valuable as exercising at every pre-expiry node.")
        return

    edge, side = ("lowest", "higher") if option.call else ("highest", "lower")
    st.caption(f"Each dot marks the {edge} underlying price on that step where exercise beats "
               f"waiting. All {side} prices on the same step also favor exercise. The grid can "
               "make this boundary jagged. Hover for timing and probabilities.")
    st.vega_lite_chart(
        {
            "Step": steps,
            "Days elapsed": 365 * option.dt * steps,
            "Underlying price": option.exercise_boundary[steps],
            "First exercise at step": first[steps],
            "Exercised by step": np.cumsum(first)[steps],
        },
        {
            "height": 240,
            "mark": {"type": "circle", "size": 24},
            "encoding": {
                "x": {"field": "Days elapsed", "type": "quantitative",
                      "scale": {"domain": [0, 365 * option.T], "nice": False}},
                "y": {"field": "Underlying price", "type": "quantitative",
                      "title": "Exercise boundary ($)", "scale": {"zero": False}},
                "tooltip": [
                    {"field": "Step", "type": "ordinal"},
                    {"field": "Days elapsed", "type": "quantitative", "format": ".3f"},
                    {"field": "Underlying price", "type": "quantitative", "format": "$.4f"},
                    {"field": "First exercise at step", "type": "quantitative", "format": ".3%"},
                    {"field": "Exercised by step", "type": "quantitative", "format": ".3%"},
                ],
            },
        },
        width="stretch",
    )
    st.caption("The boundary assumes the option is still held. Each path counts only at its first "
               "exercise. The model’s pricing probabilities can differ from real-world odds.")


def show_american_options_tab(S, K, T, r, sigma, is_call, ticker):
    steps = st.slider("Steps", value=100, min_value=10, max_value=2000, step=10)
    track = st.checkbox("Show exercise boundary and timing")
    try:
        option = BinomialTreePricer(
            S=S, K=K, T=T, r=r, sigma=sigma, steps=steps, call=is_call, ticker=ticker,
            track_exercise=track)
    except ValueError as error:
        st.error(str(error))
        return

    kind = "call" if is_call else "put"
    american, european, premium = st.columns(3)
    american.metric(f"American {kind}", f"${option.price:.2f}")
    european.metric(f"European {kind}", f"${option.european_price:.2f}")
    premium.metric("Early exercise premium", f"${option.exercise_premium:.2f}")
    st.caption("Prices per share on the same binomial tree. The premium measures the value of "
               "being able to exercise before expiry. A European tree price may differ slightly "
               "from Black–Scholes at a finite step count.")

    st.markdown("**Exercise now or wait one step?**")
    now, wait = st.columns(2)
    now.metric("Exercise value", f"${option.intrinsic:.4f}")
    wait.metric("Discounted continuation value", f"${option.continuation:.4f}")
    if T == 0:
        st.caption("The option has expired. Only the payoff at expiry remains.")
    elif abs(option.intrinsic - option.continuation) < 0.0001:
        st.caption("The two values differ by less than $0.0001 per share on this tree.")
    elif option.intrinsic > option.continuation:
        st.caption("Immediate exercise has the higher model value at the current price.")
    else:
        st.caption("Waiting has the higher model value at the current price and retains later exercise rights.")
    if track and T > 0:
        show_exercise_boundary(option)
    st.code(option)
