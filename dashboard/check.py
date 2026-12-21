"""Run from repository root with PYTHONPATH=.."""
from pathlib import Path
from unittest import TestCase

verify = TestCase()
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(str(Path(__file__).resolve().with_name("app.py")),default_timeout=30).run()
def check():
    verify.assertTrue(not app.exception, app.exception)
    verify.assertTrue(not app.error, app.error)
    print(app.title[0].value, len(app.get("plotly_chart")))

check()
app.button[0].click().run()
check()
verify.assertTrue(app.selectbox[0].value == "TTC only")
verify.assertTrue(app.selectbox[-1].value == 33)
for page in app.radio[0].options:
    app.sidebar.radio[0].set_value(page).run()
    check()
    if page == "ML performance":
        app.slider[0].set_value(.65).run()
        check()
    if page == "Braking analysis":
        app.radio[0 if app.radio[0].label.startswith("Friction") else 1].set_value("0.25").run()
        check()
        verify.assertTrue(app.metric[0].value == '87')
verify.assertTrue(app.sidebar.radio[0].value == "Data quality & monitoring")
app.sidebar.radio[0].set_value("Vehicle replay").run()
app.selectbox[0].set_value("ML only").run()
verify.assertTrue(len(app.selectbox[-1].options)==120)
app.selectbox[3].set_value("Complete").run()
verify.assertTrue(len(app.selectbox[-1].options)==103)
check()
app.sidebar.radio[0].set_value("Braking analysis").run()
for suite in ("stress","prior_holdout","development","pilot"):
    app.selectbox[0].set_value(suite).run()
    check()
    verify.assertTrue("corroborated" in app.dataframe[-2].value.index)
    verify.assertTrue("persistent" in app.dataframe[-1].value.index)
next(r for r in app.radio if r.label == "Additional comparison").set_value("randomized").run()
check()
verify.assertTrue(app.dataframe[-1].value.loc["persistent", "false warning"] == 124)
next(r for r in app.radio if r.label == "Additional comparison").set_value("confirmation").run()
check()
verify.assertTrue(app.dataframe[-1].value.loc["balanced","false warning"] == 630)
app.sidebar.radio[0].set_value("ML performance").run()
check()
for radio in app.radio:
    if radio.label.startswith("Radar corridor"):
        verify.assertTrue(any(metric.value == "6 / 14" for metric in app.metric))
        radio.set_value("2.0").run()
        check()
        verify.assertTrue(any(metric.value == "247 / 370" for metric in app.metric))
