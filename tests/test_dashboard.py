from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


class Dashboard(unittest.TestCase):
    def test_monte_carlo_comparison_uses_the_same_contract_and_seed(self):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "src" / "app.py"), default_timeout=30)
        app.run()
        self.assertFalse(app.table)
        next(item for item in app.checkbox if item.label == "Compare antithetic sampling").check().run()
        result = app.table[0].value
        self.assertEqual(result.loc["Plain"].tolist(), ["$6.6440", "$0.8280", "$1.3773"])
        self.assertEqual(result.loc["Antithetic"].tolist(), ["$5.9999", "$0.5114", "$2.0214"])

        def change_seed(seed):
            next(item for item in app.number_input if item.label == "Random seed").set_value(seed).run()

        change_seed(0)
        self.assertFalse(result.equals(app.table[0].value))
        change_seed(42)
        self.assertTrue(result.equals(app.table[0].value))
        app.sidebar.selectbox[0].select("Put")
        next(item for item in app.checkbox if item.label == "Show Plots").check().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(len(app.get("image")), 3)
        reference = next(item for item in app.metric if item.label == "Black–Scholes European put")
        self.assertEqual(reference.value, "$7.9004")
        self.assertEqual(app.table[0].value.loc["Antithetic", "Price"], "$6.6769")

    def test_rare_payoffs_warn_instead_of_claiming_precision(self):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "src" / "app.py"), default_timeout=30)
        app.run()
        next(item for item in app.checkbox if item.label == "Compare antithetic sampling").check()
        app.sidebar.number_input[2].set_value(160.0).run()
        self.assertTrue(any("1 of 200" in item.value for item in app.warning))
        self.assertEqual(app.table[0].value.loc["Antithetic", "Standard error"], "Unavailable")
        self.assertFalse(any("× the plain" in item.value for item in app.caption))
        app.sidebar.number_input[2].set_value(105.0).run()
        self.assertFalse(app.warning)
        self.assertFalse(app.exception)

    def test_boundary_chart_follows_exercise_policy(self):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "src" / "app.py"), default_timeout=30)
        app.run()
        self.assertFalse(app.get("vega_lite_chart"))
        toggle = next(item for item in app.checkbox if item.label == "Show exercise boundary and timing")
        toggle.check().run()

        def probability():
            return next(item.value for item in app.metric if item.label == "Risk-neutral probability of early exercise")

        self.assertEqual(probability(), "0.00%")
        self.assertFalse(app.get("vega_lite_chart"))
        app.sidebar.selectbox[0].select("Put").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(probability(), "59.05%")
        self.assertEqual(len(app.get("vega_lite_chart")), 1)
        app.sidebar.number_input[0].set_value(250.0).run()
        self.assertEqual(probability(), "<0.01%")
        app.sidebar.selectbox[0].select("Call").run()
        self.assertEqual(probability(), "0.00%")
        self.assertFalse(app.get("vega_lite_chart"))

    def test_american_comparison_follows_sidebar_and_recovers_from_bad_grid(self):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "src" / "app.py"), default_timeout=30)
        app.run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        def metric(label):
            return next(item.value for item in app.metric if item.label == label)

        def slider(label):
            return next(item for item in app.slider if item.label == label)

        self.assertEqual(metric("Early exercise premium"), "$0.00")
        app.sidebar.selectbox[0].select("Put").run()
        self.assertGreater(float(metric("Early exercise premium")[1:]), 0)
        slider("Risk-Free Rate (r)").set_value(0.2)
        slider("Volatility (sigma)").set_value(0.01).run()
        self.assertTrue(any("tree steps" in error.value for error in app.error))
        slider("Steps").set_value(2000).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(metric("American put"), "$5.00")
