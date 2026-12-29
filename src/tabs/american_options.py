import streamlit as st
from models.binomial_tree import BinomialTreePricer


def show_american_options_tab(S, K, T, r, sigma, is_call, ticker):
    steps = st.slider("Steps", value=100, min_value=10, max_value=2000, step=10)
    try:
        option = BinomialTreePricer(
            S=S, K=K, T=T, r=r, sigma=sigma, steps=steps, call=is_call, ticker=ticker)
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
    st.code(option)
