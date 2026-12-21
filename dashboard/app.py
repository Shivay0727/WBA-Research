"""Local WBA V2. Start from the repository root with scripts/dashboard_v2.sh."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sklearn.metrics import confusion_matrix, precision_recall_curve
import streamlit as st
import streamlit.components.v1 as components

from scripts.evaluate_vehicle_system import sensor_samples, wear_samples

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
E = ART / "evidence"
V = ART / "vehicle_system"
R = ART / "collision_risk"
N = ROOT / "data/ngsim"
TEAL, ORANGE, BLUE, GREY = "#00796d", "#c05921", "#2868ae", "#71869c"
PAGES = ["Overview", "Vehicle replay", "Signal analysis", "Scenario explorer",
         "ML performance", "Braking analysis", "Predictive maintenance", "Data quality & monitoring"]

st.set_page_config(page_title="WBA · Driving lab", layout="wide")
st.markdown("""<style>
.block-container{max-width:1380px;padding-top:2.4rem}
[data-testid=stSidebar]{background:#edf5f5}
[data-testid=stMetric]{border:1px solid #dae6e7;background:#f6fafa;color:#102e43;
border-radius:14px;padding:14px 18px;min-height:108px}
[data-testid=stMetricValue]{font-weight:650;letter-spacing:-.6px}
h1,h2,h3{letter-spacing:-.6px}div[data-testid=stCaptionContainer]{font-size:14px}
</style>""", unsafe_allow_html=True)
st.sidebar.markdown("## WBA  /  02")
st.sidebar.caption("INTELLIGENT BRAKING LAB")
page = st.sidebar.radio("Workspace", PAGES, key="workspace", label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption("Independent portfolio research · Local replay only · No vehicle control or certification")
st.sidebar.markdown("[US DOT NGSIM](https://doi.org/10.21949/1504477) · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)")
st.sidebar.caption("Trajectories filtered, paired, converted to SI units and scored.")


def load(path):
    return json.loads(path.read_text())


def metrics(items):
    for column, (label, value) in zip(st.columns(len(items)), items):
        column.metric(label, value)


def plot(fig, title, height=340):
    fig.update_layout(title=title, height=height, margin=dict(l=15, r=16, t=60, b=24),
                      font=dict(family="Arial", size=13), hovermode=fig.layout.hovermode or "closest",
                      legend=dict(orientation="h", y=-.22), colorway=[TEAL, ORANGE, BLUE, GREY])
    fig.update_yaxes(gridcolor="rgba(120,145,165,.18)")
    st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False}, theme=None)


def filters(frame, names):
    for col, (key, name) in zip(st.columns(len(names)), names):
        options = ["All"] + sorted(frame[key].unique().tolist())
        selected = col.selectbox(name, options, key=page + key)
        if selected != "All":
            frame = frame[frame[key].eq(selected)]
    if frame.empty:
        st.info("No matching events. Select a different filter.")
        st.stop()
    return frame


def bars():
    frame = pd.DataFrame(D["events"])
    fig = go.Figure()
    for key, label, color in zip(["both", "ml_only", "ttc_only", "neither", "unscored"],
                                  ["Both", "ML only", "TTC only", "Neither", "Unscored"],
                                  [TEAL, BLUE, ORANGE, "#afc4d1", "#dfcaaa"]):
        fig.add_bar(y=frame.scenario.str.replace("_", " "), x=frame[key], name=label,
                    orientation="h", marker_color=color)
    plot(fig.update_layout(barmode="stack"), "Candidate events by warning screen", 365)


def open_replay():
    st.session_state.workspace = "Vehicle replay"
    st.session_state.jump = True


def overview():
    st.caption("RECORDED TRAFFIC   /   US-101 + I-80   /   10 Hz")
    st.title("Driving evidence")
    st.write("Explore four one-minute freeway recordings and compare two simulated braking policies.")
    n = sum(e["total"] for e in D["events"])
    metrics([("Scenario rows", f"{n:,}"), ("Lead decelerations", len(cases)),
             ("Screen disagreements", int(cases.screen.isin(["ML only", "TTC only"]).sum())),
             ("3 s coverage", f"{cases.min_gap_m.notna().mean():.1%}")])
    left, right = st.columns([1.7, 1])
    with left:
        bars()
        st.caption("Events may overlap. Neither warning method supplies collision labels.")
    with right:
        st.subheader("Start with a disagreement")
        st.write("The TTC screen flags one lead deceleration that the model leaves below threshold. Inspect how the gap changes after detection.")
        st.button("Review the TTC-only event →", on_click=open_replay, type="primary")
        st.caption("TTC ≤ 3 s  ·  ML score ≥ 0.35")
    st.divider()
    st.subheader("Synthetic experiments")
    policy = D["system"]["policies"]
    metrics([("Emergency contact", f"{policy['emergency']['contact']:.1%}"),
             ("Adaptive contact", f"{policy['adaptive']['contact']:.1%}"),
             ("Pilot timing · baseline", f"{manifest['pilot']['constant_speed']['timely']} / 4"),
             ("Pilot timing · experimental", f"{manifest['pilot']['windowed_acceleration']['timely']} / 4")])
    st.warning("Timing target missed at 12 m and −6 m/s². Constant-speed TTC gave 1.30 s of warning against a 1.50 s target.")
    st.caption("Simulation results cannot establish real crash prevention.")


def selected_case():
    frame = cases.assign(coverage=np.where(cases.future_ticks.eq(30), "Complete", "Incomplete"))
    names = [("screen", "Screen at detection"), ("site", "Road"), ("period", "Recording"), ("coverage", "3 s follow-up")]
    if st.session_state.pop("jump", False):
        for k, _ in names:
            st.session_state[page+k] = "TTC only" if k == "screen" else "All"
    frame = filters(frame, names)
    ids = frame.case_id.tolist()
    last = st.session_state.get("last_case")
    default = ids.index(last) if last in ids else 0
    cid = st.selectbox(f"Event · {len(ids)} matching", ids, index=default,
                       format_func=lambda i: f"#{i}   ·   {cases.loc[i,'site'].upper()}   ·   Ego {cases.loc[i,'ego']} → Lead {cases.loc[i,'lead']}   ·   {cases.loc[i,'screen']}")
    st.session_state.last_case = cid
    return D["cases"][cid], D["traces"][cid]


def replay(signals=False):
    st.caption("RECORDED TRAFFIC   /   SAME-PAIR OBSERVATIONS")
    st.title(page)
    c, points = selected_case()
    if c["future_ticks"] < 30:
        st.caption(f"Partial follow-up · {c['future_ticks']/10:.1f} s available. Three-second outcomes are unavailable.")
    else:
        st.caption(f"Complete follow-up · Minimum future gap {c['min_gap_m']:.2f} m · Ego speed change {c['ego_delta_mps']:+.2f} m/s")
    if not signals:
        template = Path(__file__).with_name("replay.html").read_text()
        payload = json.dumps(dict(rows=points, ego=c["ego"], lead=c["lead"]), allow_nan=False).replace("<", r"\u003c")
        components.html(template.replace("__TRACE__", payload), height=955, scrolling=True)
        st.caption("Click the chart or drag the slider. Zero marks detection after one second of deceleration. Car icons are schematic. Ego travel integrates speed and lead position uses the measured gap. Dashed lines mark 0.35 and 3 s. TTC above 10 s is clipped in the chart.")
    else:
        x = pd.DataFrame(points, columns=["tick", "Gap", "Ego", "Lead", "ML", "TTC"])
        x["Time"] = x.tick / 10
        x["Closing"] = x.Ego - x.Lead
        for k in ("Ego", "Lead"):
            x[k+" acceleration"] = x[k].diff(4) / .4
        groups = [("Speed · m/s", ["Ego", "Lead"]), ("Acceleration · m/s²", ["Ego acceleration", "Lead acceleration"]),
                  ("Closing · m/s", ["Closing"]), ("Gap · m", ["Gap"]), ("TTC · s", ["TTC"]), ("ML score", ["ML"])]
        fig = make_subplots(rows=6, cols=1, shared_xaxes=True, vertical_spacing=.035)
        for row, (name, cols) in enumerate(groups, 1):
            for j, col in enumerate(cols):
                fig.add_scatter(x=x.Time, y=x[col], name=col, row=row, col=1,
                                line=dict(color=[TEAL, ORANGE][j]), showlegend=row == 1)
            fig.update_yaxes(title_text=name, row=row, col=1)
        for r, v in [(5, 3), (6, .35)]:
            fig.add_hline(y=v, row=r, col=1, line_dash="dot", line_color=ORANGE)
        fig.add_vline(x=0, line_width=1, line_color=GREY)
        fig.update_layout(hovermode="x unified", hoversubplots="axis")
        fig.update_xaxes(title_text="Seconds from detection", row=6, col=1)
        plot(fig, "Aligned measurements · 100 ms per tick", 1040)
        st.caption("Acceleration uses the preceding 0.4 s within this excerpt. Missing TTC indicates unavailable history or no closing. Model scores were trained on simulation.")
        st.dataframe(x, hide_index=True)
        st.download_button("Download trace CSV", x.to_csv(index=False), f"wba-event-{c['case_id']}.csv")


def explorer():
    st.title("Scenario explorer")
    st.caption("RECORDED TRAFFIC   /   Candidate events can overlap. Switches are scored after 400 ms of uninterrupted history.")
    f = filters(pd.read_csv(N / "events/events.csv"), [("scenario","Scenario"), ("site","Road"), ("period","Recording"), ("screen","Screen")])
    metrics([("Event rows", len(f)), ("Scored", f.score.count()), ("Unscored", f.score.isna().sum()),
             ("Distinct ego tracks", len(f.drop_duplicates(["site","period","vehicle_id"])))])
    plot(px.histogram(f, x="scenario", color="screen", barmode="stack"), "Selected events")
    st.dataframe(f, hide_index=True)
    st.download_button("Download selection", f.to_csv(index=False), "wba-events.csv")


def models():
    st.title("ML performance")
    st.caption("SYNTHETIC HOLDOUT   /   Three-second contact under constant ego speed. Threshold changes here are exploratory.")
    preds = pd.read_csv(R / "heldout_predictions.csv")
    threshold = st.slider("Classification threshold", .01, .99, .35, .01)
    tn, fp, fn, tp = confusion_matrix(preds.contact, preds.logistic >= threshold, labels=[0,1]).ravel()
    results = D["risk"]["metrics"]
    metrics([("Logistic Brier", f"{results['logistic']['brier']:.4f}"),
             ("Physics Brier", f"{results['calibrated_physics_margin']['brier']:.4f}"),
             ("Precision", f"{tp/(tp+fp):.1%}" if tp+fp else "—"), ("Recall", f"{tp/(tp+fn):.1%}")])
    a, b = st.columns(2)
    cal = pd.read_csv(R / "calibration.csv")
    pr, reliability = go.Figure(), go.Figure()
    for name, label in [("logistic","Logistic"), ("calibrated_physics_margin","Physics")]:
        precision, recall, _ = precision_recall_curve(preds.contact, preds[name])
        pr.add_scatter(x=recall, y=precision, name=label, mode="lines")
        curve = cal[cal.method == name]
        reliability.add_scatter(x=curve.mean_probability, y=curve.contact_fraction, name=label,
                                text=curve.sessions, mode="lines+markers", hovertemplate="%{x:.3f} → %{y:.3f} · n=%{text}")
    reliability.add_shape(type="line", x0=0, x1=1, y0=0, y1=1, line=dict(color=GREY,dash="dot"))
    with a:
        plot(pr.update_layout(xaxis_title="Recall",yaxis_title="Precision"), "Precision and recall")
        matrix = px.imshow([[tn,fp],[fn,tp]], text_auto=True, x=["Clear","Contact"], y=["Clear","Contact"],
                           labels=dict(x="Predicted",y="Observed"), color_continuous_scale=["#edf6f6",TEAL])
        plot(matrix, "Logistic decisions · counts")
    with b:
        plot(reliability.update_layout(xaxis_title="Mean predicted score", yaxis_title="Observed fraction"), "Calibration by score band")
        hist = px.histogram(preds, x="logistic", color=preds.contact.map({0:"Clear",1:"Contact"}),
                            nbins=30, labels={"logistic":"Logistic score","color":"Outcome"})
        hist.add_vline(x=threshold, line_dash="dot")
        plot(hist, "Score distribution")
    model = load(ROOT / "service/collision_model.json")
    plot(go.Figure(go.Bar(y=model["features"], x=model["weights"], orientation="h",
                          marker_color=[TEAL if v > 0 else ORANGE for v in model["weights"]])),
         "Standardized coefficients · log odds per training standard deviation", 290)
    st.caption("Coefficients describe the fitted model conditional on other inputs. They do not identify causal effects.")
    if external:
        st.subheader("100-Car study · Independent event labels")
        st.caption("Highest model score in the three seconds before incident onset. Ranking compares crashes with near-crashes. The model was trained on simulated contacts.")
        width = st.radio("Radar corridor half-width (m)", ["1.5","1.0","2.0"], horizontal=True)
        study = external["public"][width]
        g = study["groups"]
        metrics([("Scored crashes",f"{g['Crash']['scored']} / {g['Crash']['total']}"),
                 ("Scored near-crashes",f"{g['Near-Crash']['scored']} / {g['Near-Crash']['total']}"),
                 ("Event ROC AUC",f"{study['auc']:.3f}"),
                 ("95% vehicle bootstrap", "–".join(f"{v:.2f}" for v in study["interval"]))])
        st.warning("Only six crashes have usable model scores. A near-crash can warrant a warning. This sample cannot establish fleet calibration or false alarm rates.")
        st.caption(f"At least one radar target was available in {g['Crash']['radar']} crash windows and {g['Near-Crash']['radar']} near-crash windows. The nearest target may differ from the incident vehicle.")
        st.markdown("[100-Car Naturalistic Driving Study](https://doi.org/10.15787/VTT1/CEU6RB)")
    st.subheader("Training versus recorded traffic")
    shift = pd.read_csv(N / "signal_review/features.csv")
    shift.columns = ["Source","Quantile","Gap (m)","Closing (m/s)","Ego (m/s)","Lead accel (m/s²)"]
    feature = st.selectbox("Feature", list(shift.columns[2:]), index=2)
    plot(px.bar(shift, x=shift.Quantile.map({.01:"1st",.5:"Median",.99:"99th"}), y=feature,
                color="Source", barmode="group",labels={"x":"Percentile"}), feature)
    st.caption("4,000 training sessions and 1,123 first eligible traffic observations. The NGSIM recordings lack independent collision labels.")


def braking():
    st.title("Braking analysis")
    st.caption("SIMULATION   /   Paired seeds · Adaptive minus emergency-only · 95% percentile bootstrap intervals")
    mu = st.radio("Friction coefficient", ["all","0.25","0.55","0.85"], horizontal=True)
    pairs = pd.DataFrame(D["policies"])
    group = pairs[pairs.mu == mu].copy()
    raw = pd.read_csv(V / "policy_replays.csv")
    if mu != "all":
        raw = raw[raw.true_mu.eq(float(mu))]
    contact = group.iloc[0]
    metrics([("Pairs",int(contact.pairs)), ("Emergency",f"{contact.emergency:.1%}"),
             ("Adaptive",f"{contact.adaptive:.1%}"), ("Change",f"{100*contact.delta:+.1f} pp")])
    if mu == "0.25":
        st.warning("Both methods had identical contact outcomes in these pairs. This does not establish equivalence on unseen roads.")
    a,b = st.columns(2)
    with a:
        h = pairs[pairs.metric.eq("contact")]
        ci = go.Figure(go.Scatter(x=h.mu.map(lambda m:"μ "+m), y=100*h.delta, mode="markers",
            marker=dict(size=11,color=TEAL), error_y=dict(type="data", symmetric=False,
            array=100*(h.high-h.delta),arrayminus=100*(h.delta-h.low))))
        ci.add_hline(y=0,line_dash="dot")
        plot(ci, "Contact change · percentage points by friction")
    with b:
        plot(px.histogram(raw, x="impact_speed_mps", color="policy", barmode="overlay",
                          opacity=.65,labels={"impact_speed_mps":"Relative speed (m/s)"}), "Impact speed · zero includes no contact")
    plot(px.box(raw, x="policy", y="peak_jerk_mps3", color="policy", labels={"peak_jerk_mps3":"Peak jerk (m/s³)"}), "Comfort · peak jerk", 295)
    st.caption("Contact values in the table are fractions. Jerk measures rate of acceleration change. Intervals condition on simulator assumptions.")
    st.dataframe(group, hide_index=True)
    st.subheader("Warning timing pilot")
    st.caption("Target ≥ 1.5 s of warning with zero false warnings on steady controls.")
    pilot = pd.DataFrame(D["pilot"])
    st.dataframe(pilot[["method","scenario_id","lead_time_s","result"]], hide_index=True)

    st.subheader("Experimental acceleration comparison")
    st.caption("Paired synthetic replay only. The API still serves constant-speed TTC.")
    path = ROOT / "data/fcw_sample/acceleration_review.csv"
    if not path.exists():
        st.info("Run scripts/benchmark_acceleration.py to populate the comparison.")
        return
    table = pd.read_csv(path)
    suite = st.selectbox("Test suite", ["pilot", "development", "prior_holdout", "stress"])
    rows = table[table.suite.eq(suite)]
    if suite == "pilot":
        delay = st.selectbox("Delivery delay (s)", sorted(rows.delay_s.unique()))
        rows = rows[rows.delay_s.eq(delay)]
        st.dataframe(rows[rows.scenario_id.eq("brake_12m_6")][
            ["scenario_id","method","lead_time_s","result","source"]], hide_index=True)
    if suite == "stress":
        st.warning("Brief hard braking triggers extra warnings. These scenarios include recovery without contact.")
        noise = st.selectbox("Gap noise standard deviation (m)", sorted(rows.gap_sd_m.unique()))
        rows = rows[rows.gap_sd_m.eq(noise)]
    counts = pd.crosstab(rows.method, rows.result)
    st.dataframe(counts)
    release = ROOT / "data/fcw_sample/release_trials.csv"
    if release.exists():
        st.subheader("Warning rules · Paired trials")
        st.caption("Balanced checks a speed trend against the measured range change. Persistent requires repeated acceleration evidence. Both retain immediate constant-speed warnings.")
        release_rows = pd.read_csv(release)
        selection = st.radio("Additional comparison", ["confirmation", "stress", "randomized", "exploratory"], horizontal=True)
        chosen = release_rows[release_rows.suite.eq(selection)]
        st.dataframe(pd.crosstab(chosen.method, chosen.result))
        st.caption("Counts pool noise and delays. Confirmation uses 2,500 pairs with seeds excluded from development.")
        if selection == "confirmation":
            plot(px.bar(chosen[chosen.result.isin(["timely","false warning"])].groupby(
                ["delay_s","method","result"]).size().reset_index(name="Events"),
                x="method", y="Events", color="result", barmode="group", facet_col="delay_s"),
                "Timing trade-off by delivery delay (seconds)", 420)
            if external:
                for name,key in [("False warnings","false"), ("Timely warnings","timely")]:
                    r = external[key]
                    lo, hi = r["interval_pp"]
                    st.write(f"{name} · balanced minus persistent {r['change_pp']:+.2f} percentage points (95% paired interval {lo:+.2f} to {hi:+.2f}).")
            st.warning("Fewer timely warnings at 0 and 100 ms delay. The candidate remains experimental.")
    st.caption("Corroborated requires rising closing speed and a consistent change in gap. Counts are repeated scenario trials. The prior holdout was previously reviewed.")


def maintenance():
    st.title("Predictive maintenance")
    st.caption("SYNTHETIC ASSETS   /   Five early inspections · Linear wear projection to a 3 mm threshold")
    wear = pd.read_csv(V / "maintenance.csv")
    observed = wear[~wear.censored].copy()
    observed["error_days"] = observed.predicted_service_day - observed.observed_service_day
    seed = int(st.selectbox("Asset seed", wear.seed.tolist()))
    row = wear.loc[wear.seed == seed].iloc[0]
    samples, _, _ = wear_samples(seed)
    days, mm = np.array(samples).T
    slope, intercept = np.polyfit(days, mm, 1)
    metrics([("Estimated days left at day 60",f"{row.predicted_service_day-60:.1f}"),
             ("Follow-up",f"{row.followup_day:.1f} days"),
             ("Outcome","Censored" if row.censored else "Observed"),
             ("Observed MAE",f"{observed.error_days.abs().mean():.2f} days")])
    axis = np.linspace(0,row.predicted_service_day,100)
    fig = go.Figure()
    fig.add_scatter(x=axis,y=intercept+axis*slope,name="Linear estimate",mode="lines")
    fig.add_scatter(x=days,y=mm,name="Inspections",mode="markers",marker_size=10)
    fig.add_hline(y=3,line_dash="dot",annotation_text="3 mm")
    fig.add_vline(x=row.followup_day,line_dash="dash",annotation_text="Follow-up ends")
    plot(fig.update_layout(xaxis_title="Day",yaxis_title="Thickness (mm)"), "Pad thickness over time")
    st.caption(f"{len(observed)} observed crossings contribute to the error metric. {wear.censored.sum()} censored assets have no known crossing time during observation.")
    plot(px.histogram(observed,x="error_days",nbins=30,labels={"error_days":"Predicted minus observed day"}), "Crossing-time error")
    faults = pd.read_csv(V / "sensor_faults.csv")
    st.subheader("Sensor consistency")
    metrics([("Injected biases",faults.injected_fault.sum()), ("Detected",faults.detected.sum()),
             ("Sessions with false alarms",faults.false_alarm.sum())])
    trial = int(st.selectbox("Sensor seed",faults.seed.tolist()))
    faulty, data = sensor_samples(trial)
    tick, residual = np.array(data).T
    fig = go.Figure(go.Scatter(x=tick/10,y=residual,mode="lines+markers"))
    fig.add_hline(y=2,line_dash="dot",line_color=ORANGE,annotation_text="Alarm threshold")
    if faulty:
        fig.add_vline(x=2,line_dash="dash",annotation_text="Bias injected")
    plot(fig.update_layout(xaxis_title="Time (s)",yaxis_title="Absolute rate residual (m/s)"), "Sensor rate versus change in measured distance")


def quality():
    st.title("Data quality & monitoring")
    st.caption("LOCAL RUN   /   Snapshot of generated files. Live service telemetry is available in the API logs only.")
    metrics([("Complete histories",cases.min_gap_m.count()),("Incomplete histories",cases.min_gap_m.isna().sum()),
             ("Unscored events",sum(e["unscored"] for e in D["events"]))])
    s = load(N / "later/report.json")["sites"]
    st.dataframe(pd.DataFrame(s).T[["raw","duplicates","vehicles","matched","scored","complete"]])
    st.caption("Counts above refer to observations except vehicles. Incomplete three-second outcomes remain unknown.")
    plot(px.histogram(cases,x="screen",color=np.where(cases.future_ticks==30,"Complete","Incomplete"),
                      labels={"color":"Follow-up"}), "Coverage by warning screen")
    st.subheader("Run integrity")
    st.dataframe(pd.DataFrame([{"File":k, "SHA-256": "Matched" if digest(ROOT/k)==v else "Changed"}
                               for k,v in manifest["sha256"].items()]),hide_index=True)
    st.json(manifest["versions"])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


manifest = load(E / "verification.json")
if manifest.get("status") != "local checks passed":
    st.error("The local build is incomplete. Run python -m scripts.run_project.")
    st.stop()
if any(digest(ROOT/k) != v for k,v in manifest["sha256"].items()):
    st.error("Verified outputs changed. Rebuild the project before interpreting results.")
    st.stop()
external = (load(ART / "100car/acceptance.json")
            if "artifacts/100car/acceptance.json" in manifest["sha256"] else None)
D = load(E / "review.json")
cases = pd.DataFrame(D["cases"])
views = [overview, replay, lambda: replay(True), explorer, models, braking, maintenance, quality]
views[PAGES.index(page)]()
