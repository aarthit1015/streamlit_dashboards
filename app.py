# app.py
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
from db_connection import get_engine, read_sql_file
from sqlalchemy import text

st.set_page_config(page_title="EdgeStone Opportunity Pipeline", layout="wide")

st.sidebar.title("Filters")
st.sidebar.markdown("Select filters to apply to the dashboard.")

@st.cache_data(ttl=300)
def load_opportunities():
    engine = get_engine()
    sql = read_sql_file("queries/opportunities.sql")
    with engine.connect() as conn:
        df = pd.read_sql_query(sql, conn)
    # normalize datetime columns
    for col in ("date_open", "date_closed", "create_date"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    # month and quarter fields (friendly)
    if "month_start" in df.columns:
        df["month"] = pd.to_datetime(df["month_start"], errors="coerce").dt.strftime("%Y-%m")
    if "quarter" in df.columns:
        df["quarter"] = df["quarter"].astype(str)
    # derived status (simple heuristic)
    def derive_status(row):
        if row.get("total_order_count", 0) > 0:
            return "Won"
        if pd.notna(row.get("date_closed")):
            return "Closed"
        return "Open"
    df["status"] = df.apply(derive_status, axis=1)
    return df

df = load_opportunities()

# Sidebar filters
salespersons = ["All"] + sorted([s for s in df["salesperson"].dropna().unique().tolist()])
teams = ["All"] + sorted([str(t) for t in df["team_id"].dropna().unique().tolist()])
quarters = ["All"] + sorted([q for q in df["quarter"].dropna().unique().tolist()])

sel_person = st.sidebar.selectbox("Sales Person", salespersons)
sel_team = st.sidebar.selectbox("Team ID", teams)
sel_quarter = st.sidebar.selectbox("Quarter", quarters)

filtered = df.copy()
if sel_person != "All":
    filtered = filtered[filtered["salesperson"] == sel_person]
if sel_team != "All":
    filtered = filtered[filtered["team_id"].astype(str) == sel_team]
if sel_quarter != "All":
    filtered = filtered[filtered["quarter"] == sel_quarter]

# KPIs
total_opps = len(filtered)
total_expected_revenue = filtered["expected_revenue"].fillna(0).sum()
total_orders_amount = filtered["total_order_amount"].fillna(0).sum()
total_invoices_amount = filtered["invoice_amount_total"].fillna(0).sum()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Opportunities", f"{total_opps}")
k2.metric("Expected Revenue", f"{total_expected_revenue:,.2f}")
k3.metric("Sales Orders Amount", f"{total_orders_amount:,.2f}")
k4.metric("Invoiced Amount", f"{total_invoices_amount:,.2f}")

st.markdown("---")

# Top charts row
c1, c2, c3 = st.columns([1,1,1])

# 1) Opportunity by status/stage (stage_id present; stage names are in crm_stage — if you want names, join that table)
stage_counts = filtered.groupby("status").size().reset_index(name="count")
fig_stage = px.bar(stage_counts, x="status", y="count", title="Opportunities by Status")
c1.plotly_chart(fig_stage, use_container_width=True)

# 2) Overall vs Current Quarter
current_quarter = datetime.now().strftime("Q") + str((datetime.now().month-1)//3 + 1)
# simpler: compare selected quarter or current
if sel_quarter != "All":
    curq = sel_quarter
else:
    curq = filtered["quarter"].mode().iloc[0] if not filtered["quarter"].isna().all() else None

overall_vs_q = [
    {"Type":"Overall Opportunities", "Count": len(df)},
    {"Type": f"Selected Quarter ({curq})" if curq else "Selected Quarter", "Count": len(filtered[filtered["quarter"]==curq]) if curq else 0}
]
fig_overall = px.bar(pd.DataFrame(overall_vs_q), x="Type", y="Count", title="Overall vs Selected Quarter")
c2.plotly_chart(fig_overall, use_container_width=True)

# 3) Top opportunities by expected_revenue or order amount
top_by_expected = filtered.sort_values("expected_revenue", ascending=False).head(10)
if top_by_expected.empty:
    c3.write("No opportunities")
else:
    fig_top = px.bar(top_by_expected, x="expected_revenue", y="opportunity_name", orientation="h",
                     title="Top Opportunities by Expected Revenue", height=400)
    c3.plotly_chart(fig_top, use_container_width=True)

st.markdown("---")

# Second row charts
c4, c5, c6 = st.columns([1,1,1])

# 4) Won / Closed in last 7 days
last_7 = filtered[filtered["date_closed"] >= (pd.Timestamp.now() - pd.Timedelta(days=7))]
if not last_7.empty:
    wl = last_7.groupby(["status","salesperson"]).size().reset_index(name="count")
    fig_wl = px.bar(wl, x="status", y="count", color="salesperson", barmode="group",
                    title="Opportunities Won/Closed in Last 7 Days")
    c4.plotly_chart(fig_wl, use_container_width=True)
else:
    c4.write("No opportunities closed in last 7 days")

# 5) New opportunities created in last 7 days
new_last_7 = filtered[filtered["create_date"] >= (pd.Timestamp.now() - pd.Timedelta(days=7))]
if not new_last_7.empty:
    new_count = new_last_7.groupby("salesperson").size().reset_index(name="count")
    fig_new = px.bar(new_count, x="salesperson", y="count", title="New Opportunities (last 7 days)")
    c5.plotly_chart(fig_new, use_container_width=True)
else:
    c5.write("No new opportunities in last 7 days")

# 6) Month-wise opportunity counts
if "month" in filtered.columns:
    month_counts = filtered.groupby("month").size().reset_index(name="count").sort_values("month")
    fig_month = px.bar(month_counts, x="month", y="count", title="Opportunities by Month")
    c6.plotly_chart(fig_month, use_container_width=True)
else:
    c6.write("Month data not available")

st.markdown("---")

# Detailed table (searchable)
st.subheader("Opportunities table (click rows to inspect)")
st.dataframe(filtered[[
    "opportunity_id", "opportunity_name", "salesperson", "partner_name", "status",
    "expected_revenue", "probability", "total_order_amount", "invoice_amount_total",
    "create_date", "date_open", "date_closed", "quarter"
]].sort_values("create_date", ascending=False).reset_index(drop=True), height=400)

st.markdown("**Notes:**")
st.markdown("- Status derived: 'Won' if sale orders found for opportunity; 'Closed' if `date_closed` set; otherwise 'Open'.")
st.markdown("- Invoice aggregation uses `account_move.invoice_origin` heuristics; if yours differs you may need to adapt `queries/opportunities.sql`.")
