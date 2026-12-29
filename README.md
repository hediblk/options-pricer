# Options Pricer

[Live dashboard](https://hediblk-options-pricer.streamlit.app/)

## Goal

This is my attempt at implementing the Black-Scholes, Binomial Tree, and Monte Carlo models in Python for pricing European and American call and put options. The implementation also includes the ability to fetch current stock/ETF prices using the `yfinance` library so it is for example possible to price an SPY call option using the current SPY price.

You can also find the implied volatility given a market option price using the Newton Raphson root finding method.

## Streamlit dashboard

Install the dependencies and run the dashboard:

```bash
uv sync --locked
uv run --frozen streamlit run src/app.py
```

A new browser window should open with the dashboard at `http://localhost:8501`. If not, you can manually open this address in your browser.

## Compare American and European exercise

In **American Options**, try a put with a $100 underlying price, a $105 strike, one year remaining, 5% interest, 20% volatility and 2,000 steps. The American price is about $8.74. Immediate exercise pays $5. The ability to exercise later is valuable even though waiting is optimal at this price in the model.

The tab prices both contracts on the same Cox–Ross–Rubinstein tree so that the premium isolates the exercise right. The continuation value discounts the next step’s American values, preserving later exercise rights. Change the step count to see discretization effects. The European tab uses the continuous Black–Scholes formula. All prices are per share, before fees.

Select **Show exercise boundary and timing**. For this put, about 60% of paths exercise before expiry under the tree’s risk-neutral probabilities. These probabilities describe the pricing model and can differ from real-world odds. Each dot marks the highest underlying price on that step where exercising the put beats waiting. A missing dot means no node favors exercise. A coarse grid can make the boundary jagged.

Hover over a dot to see the probability of first exercise at that step and the cumulative probability up to that step. The model counts each path once and waits on ties. Switching to a call at the same rate gives zero early exercise probability because the model assumes no dividends.

For Python use, pass `track_exercise=True` to `BinomialTreePricer`. The arrays `exercise_boundary` and `first_exercise_probability` start at step zero and exclude expiry. A missing boundary is `NaN`. Tracking stores one boundary per step and propagates the remaining path probabilities forward using linear memory.

## Compare Monte Carlo precision

In **Monte Carlo Sim**, select **Compare antithetic sampling**. With the default call, 200 paths and seed 42, the antithetic standard error is about $0.51 compared with $0.83 for plain sampling. Yet the antithetic price is farther from the $8.02 Black–Scholes value on this run. Standard error estimates the spread of prices across repeated runs. Change the seed to see how the gap varies, or select **Show Plots** to compare running estimates.

`MonteCarloPricer(N=200, seed=42, antithetic=True)` prices 100 independent pairs of opposite shocks. Each pair’s average payoff contributes one observation to the standard error. Use an even `N` of at least four for pairs, or at least two paths for plain sampling. The tab flags fewer than ten positive observations and withholds precision comparisons when the sample shows no variation despite a stochastic payoff.

## Offline verification

After `uv sync --locked`, run `PYTHONPATH=src uv run --locked python -m unittest discover -s tests -v`. The suite checks pricing, first-exercise probabilities against hand-calculated paths, and Streamlit interactions with manual inputs. It does not use a broker or request market quotes.

## Hosting a public demo

Keep Streamlit and deploy on [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud), which offers free hosting connected to GitHub:

1. Push the dashboard changes to `hediblk/options-pricer` on GitHub.
2. Sign in to [Community Cloud](https://share.streamlit.io/) with GitHub and select **Create app**.
3. Select repository `hediblk/options-pricer`, branch `main`, and entrypoint `src/app.py`.
4. In **Advanced settings**, select Python **3.11** to match the locally verified environment. No app secrets are required.
5. Choose an available `*.streamlit.app` subdomain, deploy, and set the app's sharing settings to public.
6. Open the URL in a signed-out browser to verify access, then include the demo and GitHub repository links in your CV.

Community Cloud supports the existing `uv.lock`, so a separate `requirements.txt` is unnecessary. See the official [dependency](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) and [deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) instructions.

Apps [sleep after 12 hours without traffic](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app#app-hibernation); visitors can wake them. If an always-available demo is essential, use a paid Python web service such as Render instead. Streamlit can run there without a framework migration.

[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) serves static websites and cannot run this Python app. It can host a portfolio page that links to the dashboard.

## Model and data notes

- Pricing assumes constant volatility and interest rates, with no dividends. Black–Scholes and Monte Carlo price European options; the CRR tree allows American exercise.
- Yahoo Finance supplies the latest available daily close, rather than a streaming quote. Stock prices and option midpoints are cached for five minutes. When quotes are unavailable, the dashboard accepts manual inputs.
- Implied volatility uses a bounded Newton–Raphson solver with bisection fallback between 1% and 200%. A price outside that range produces a message instead of an invalid result. Stock option quotes may be American, so their European-model IV is an approximation.
- Greeks use annual theta and vega/rho per 1.0 change in volatility/rate. Divide vega or rho by 100 for a one percentage point change.
- Low volatility combined with high rates can require more tree steps for valid CRR probabilities. The dashboard reports the required minimum. At the exact limit only one path has positive pricing probability, so the model uses that path directly.
