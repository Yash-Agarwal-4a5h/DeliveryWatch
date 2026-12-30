"""Interactive delivery workbench. Each source uses a session-local snapshot."""
import csv
import io
import sqlite3
from contextlib import closing
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from pipeline import ROOT, ingest, records
from reporting import audit, render_html
from showcase import simulate


@st.cache_data(scope="session", max_entries=2, show_spinner="Validating delivery revisions…")
def snapshot(raw, name):
    with closing(sqlite3.connect(":memory:")) as db:
        if raw is None:
            orders, bad, name = simulate(db)
        else:
            bad = ingest(db, io.StringIO(raw.decode("utf-8-sig"), newline=""), name)
            orders = list(records(db))
        meta = audit(db)
    report = render_html(orders, bad, name, meta, demo=raw is None)
    frame = pd.DataFrame(orders)
    if not frame.empty:
        frame["revision"] = frame.revision.astype(str)
    return frame, bad, pd.DataFrame(meta["runs"]), report


def chart(frame, dimension, measures, description, stacked=False):
    series = []
    for key in measures:
        item = {"type": "bar", "name": key, "encode": {"x": dimension, "y": key},
                "barMaxWidth": 36}
        if stacked:
            item["stack"] = "orders"
        series.append(item)
    st.echarts_chart({
        "dataset": {"source": frame}, "legend": {},
        "grid": {"top": 42, "bottom": 42, "left": 45, "right": 20},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "category", "axisLabel": {"hideOverlap": True}},
        "yAxis": {"type": "value"}, "series": series,
    }, height=300, alt=description)


def safe_csv(frame):
    result = frame.copy()
    for key in result.select_dtypes(include=["object", "string"]):
        result[key] = result[key].map(
            lambda v: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v
        )
    return result.to_csv(index=False).encode("utf-8-sig")


st.set_page_config(page_title="DeliveryWatch · Analytics", page_icon=":material/package_2:", layout="wide")
with st.sidebar:
    st.title("DeliveryWatch", icon=":material/package_2:")
    upload = st.file_uploader("Import a snapshot", type="csv",
                              help="Use the seven columns in the sample. Uploads stay separate from the CLI database.")
    sample = st.segmented_control("Example dataset", ["Six months", "Small fixture"],
                                  default="Six months", required=True, disabled=upload is not None, key="sample")
    st.download_button("Sample CSV", (ROOT/"events.csv").read_bytes(), "events.csv", "text/csv",
                       icon=":material/download:", width="stretch")
    raw = upload.getvalue() if upload else (ROOT/"events.csv").read_bytes() if sample == "Small fixture" else None
    name = upload.name if upload else "events.csv"

st.title("Delivery analytics", anchor=False)
mode = st.segmented_control("Workspace", ["Overview", "Reviews", "Orders", "Pipeline"],
                            default="Overview", required=True, key="workspace", label_visibility="collapsed")
try:
    df, rejected, runs, report = snapshot(raw, name)
except (ValueError, csv.Error) as exc:
    st.error(f"Import failed. {exc}")
    st.stop()

with st.sidebar:
    st.divider()
    st.caption(f"{'Uploaded snapshot' if upload else 'Synthetic demo'} · {len(df):,} orders")
    st.download_button("Full offline dashboard", report.encode("utf-8"), "dashboard.html", "text/html",
                       icon=":material/download:", type="primary", width="stretch")
    st.caption("Includes all dates, regions and customer text. Keep the file private.")

if mode == "Pipeline" or df.empty:
    if df.empty:
        st.warning("No valid deliveries. Check the source rows below.")
    latest = runs.iloc[0]
    st.subheader("Latest import")
    for col, field in zip(st.columns(4), ["input_rows", "inserted", "corrected", "rejected"]):
        col.metric(field.replace("_", " ").capitalize(), f"{latest[field]:,}", border=True)
    st.dataframe(runs, hide_index=True, alt="Committed imports with outcomes and current order counts")
    st.subheader("Rejected rows")
    if rejected:
        errors = pd.DataFrame(rejected, columns=["Line", "Reason"])
        st.dataframe(errors, hide_index=True, alt="CSV line numbers and reasons for rejected records")
        st.download_button("Download rejections", safe_csv(errors), "rejected.csv", "text/csv")
    else:
        st.success("All rows passed validation.")
    st.stop()

first, last = date.fromisoformat(df.delivered.min()), date.fromisoformat(df.delivered.max())
with st.sidebar:
    period = st.date_input("Delivery dates", (last-timedelta(days=29) if raw is None else first, last),
                           min_value=first, max_value=last)
    regions = st.multiselect("Regions", sorted(df.region.unique()), placeholder="All regions", key="regions")
if not isinstance(period, tuple) or len(period) != 2:
    st.info("Choose both dates to compare deliveries.")
    st.stop()
df = df[df.delivered.between(period[0].isoformat(), period[1].isoformat())]
if regions:
    df = df[df.region.isin(regions)]
if df.empty:
    st.info("No orders match these dates and regions.")
    st.stop()

late = df[df.days > 0]
low = late[late.score <= 2]
written = low[low.review != ""]
hits = written.topic.isin(["Delay", "Both"]).sum()
if mode == "Overview":
    a, b, c, d = st.columns(4)
    a.metric("Total orders", f"{len(df):,}", border=True)
    b.metric("On-time rate", f"{1-len(late)/len(df):.1%}", border=True)
    c.metric("Avg. delay", f"{late.days.mean():.1f} days" if len(late) else "—", border=True,
             help="Late orders only")
    d.metric("Avg. rating", f"{df.score.mean():.2f} / 5", border=True)
    with st.card("Delivery volume") as volume:
        grain = volume.header_extras.segmented_control("Group dates", ["Day", "Month"],
                    default="Day", required=True, key="grain", label_visibility="collapsed")
        time_key = df.delivered.str[:7] if grain == "Month" else df.delivered
        volume_df = df.groupby(time_key).days.agg(
            **{"On time or early": lambda s: (s <= 0).sum(), "Late": lambda s: (s > 0).sum()}
        ).reset_index()
        chart(volume_df, "delivered", ["On time or early", "Late"],
              f"{len(late):,} late deliveries among {len(df):,} orders, grouped by {grain.lower()}.", True)
    with st.card("Region scorecard"):
        summary = df.assign(late=df.days.gt(0)).groupby("region").agg(
            Orders=("order_id", "size"), Late=("late", "sum"), Rating=("score", "mean")
        ).sort_values("Orders", ascending=False).reset_index()
        summary["On time"] = 100*(1-summary.Late/summary.Orders)
        st.dataframe(summary, hide_index=True, alt="On-time percentage, late count and mean rating by region",
                     column_config={"On time": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
                                    "Rating": st.column_config.NumberColumn(format="%.2f")})
        st.download_button("Regional summary", safe_csv(summary), "regions.csv", "text/csv")
elif mode == "Reviews":
    a, b, c, d = st.columns(4)
    a.metric("Late with 1–2 stars", f"{len(low):,}", border=True)
    b.metric("Written reviews", f"{len(written):,}", border=True)
    c.metric("Delay mentions", f"{hits:,}", border=True)
    d.metric("Mention rate", f"{hits/len(written):.1%}" if len(written) else "—", border=True)
    st.caption("Delay and Both count as mentions. Only written low-rated late reviews enter the denominator.")
    left, right = st.columns(2)
    with left, st.card("Topics in low-rated late reviews"):
        if len(written):
            topics = written.topic.value_counts().rename_axis("Topic").reset_index(name="Reviews")
            chart(topics, "Topic", ["Reviews"], f"Most frequent topic among written complaints is {topics.Topic.iloc[0]}.")
        else:
            st.info("No written reviews in this group.")
    with right, st.card("Ratings across all orders"):
        ratings = df.score.value_counts().reindex(range(1, 6), fill_value=0).rename_axis("Stars").reset_index(name="Orders")
        ratings["Stars"] = ratings.Stars.astype(str)
        chart(ratings, "Stars", ["Orders"], f"{len(df[df.score <= 2]):,} orders have a one- or two-star rating.")
    st.caption("English and Portuguese keyword matches do not establish causation.")
else:
    a, b, c = st.columns([2, 2, 3])
    kind = a.selectbox("Order group", ["All orders", "Late", "Late with 1–2 stars", "Delay mentions in low-rated late reviews"], key="kind")
    topics = b.multiselect("Topics", sorted(df.topic.unique()), key="topics")
    query = c.text_input("Search review or order ID", key="query")
    view = {"All orders": df, "Late": late, "Late with 1–2 stars": low,
            "Delay mentions in low-rated late reviews": written[written.topic.isin(["Delay", "Both"])]}[kind]
    if topics:
        view = view[view.topic.isin(topics)]
    if query:
        view = view[view.review.str.contains(query, case=False, regex=False) |
                    view.order_id.str.contains(query, case=False, regex=False)]
    st.caption(f"{len(view):,} matching orders · Positive days indicate a delay.")
    st.dataframe(view, hide_index=True, alt="Matching deliveries, dates, ratings, topics and full review text")
    st.download_button("Export selection", safe_csv(view), "selection.csv", "text/csv", disabled=view.empty)
