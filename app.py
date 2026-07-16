"""
NSE Pre-Open Market — Golden Combination Scanner
==================================================
Upload the CSV you download from the NSE pre-open market page
(usually named `MW-Pre-Open-Market-*.csv`) and this app ranks stocks
by a combined "Score" of %CHNG + Final Quantity + Value,
plus adds the same visual/analytical layer as the live-API tracker:
bar chart, market-breadth donut, near-circuit flags, and a
conviction-weighted watchlist.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="NSE Pre-Open Golden Scanner", layout="wide")
st.title("🌟 NSE Pre-Open Market Golden Combination Scanner")
st.markdown("**Find Best Stocks: High %CHNG + High Quantity + High Value**")


# -------------------------------------------------------------------
# Data prep
# -------------------------------------------------------------------
def clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [col.strip().replace("\n", " ").replace("  ", " ") for col in df.columns]
    return df


def coerce_numeric(df: pd.DataFrame, cols) -> pd.DataFrame:
    df = df.copy()
    for col in cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.replace(",", "").str.strip()
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def add_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Same spirit as the live-tracker's add_trade_signals(), adapted to
    the fields actually present in the NSE pre-open CSV export."""
    df = df.copy()

    # Golden score: lower rank sum = better (rank 1 = best in each metric)
    df["Rank_%CHNG"] = df["%CHNG"].rank(ascending=False)
    df["Rank_Qty"] = df["FINAL QUANTITY"].rank(ascending=False)
    df["Rank_Value"] = df["VALUE (₹ Crores)"].rank(ascending=False)
    df["Score"] = df["Rank_%CHNG"] + df["Rank_Qty"] + df["Rank_Value"]

    # 52-week distance, if columns exist
    if "52W H" in df.columns:
        df["DistFrom52WHighPct"] = np.where(
            df["52W H"] > 0, (df["IEP"] - df["52W H"]) / df["52W H"] * 100, np.nan
        )
    if "52W L" in df.columns:
        df["DistFrom52WLowPct"] = np.where(
            df["52W L"] > 0, (df["IEP"] - df["52W L"]) / df["52W L"] * 100, np.nan
        )

    # Near-circuit flag (NSE circuit bands are typically 5/10/20%; 9% is a
    # conservative early-warning threshold, same as the live tracker)
    df["NearCircuitFlag"] = df["%CHNG"].abs() >= 9

    # Conviction-weighted watch score: bigger move + bigger value = higher conviction
    value_norm = (df["VALUE (₹ Crores)"] / df["VALUE (₹ Crores)"].max()).fillna(0)
    df["WatchScore"] = df["%CHNG"].abs() * (1 + value_norm)

    return df


# -------------------------------------------------------------------
# Ranked summary table (Rank / Combined Score / Comment)
# -------------------------------------------------------------------
def combined_score_label(rank: int, n: int) -> str:
    """Turn a relative rank position into a qualitative tag."""
    frac = rank / n
    if frac <= 0.1:
        return "Very Strong"
    elif frac <= 0.3:
        return "Excellent"
    elif frac <= 0.5:
        return "Very Good"
    elif frac <= 0.7:
        return "Good"
    else:
        return "Average"


def build_ranked_summary_table(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Builds the Rank/Symbol/%CHNG/Final Quantity/Value/Combined Score/Comment
    table — already sorted by Score, so just take the top n."""
    top = df.sort_values("Score").head(n).reset_index(drop=True).copy()
    top["Rank"] = top.index + 1

    max_qty = top["FINAL QUANTITY"].max()
    max_value = top["VALUE (₹ Crores)"].max()
    qty_p75 = top["FINAL QUANTITY"].quantile(0.75)
    chng_p75 = top["%CHNG"].quantile(0.75)

    def comment(row) -> str:
        if row["Rank"] == 1:
            return "Best Overall"
        if row["FINAL QUANTITY"] == max_qty:
            return "Highest Quantity"
        if row["%CHNG"] < 0 and row["FINAL QUANTITY"] >= qty_p75:
            return "High Volume but Negative"
        if row["VALUE (₹ Crores)"] == max_value:
            return "High Value"
        if row["%CHNG"] >= chng_p75 and row["FINAL QUANTITY"] >= qty_p75:
            return "Large Cap + Volume"
        if row["%CHNG"] >= chng_p75:
            return "Strong Momentum" if row["Rank"] <= n / 2 else "Big Price Move"
        return "-"

    top["Combined Score"] = top["Rank"].apply(lambda r: combined_score_label(r, n))
    top["Comment"] = top.apply(comment, axis=1)

    return top[
        ["Rank", "SYMBOL", "%CHNG", "FINAL QUANTITY", "VALUE (₹ Crores)", "Combined Score", "Comment"]
    ].rename(columns={"SYMBOL": "Symbol", "FINAL QUANTITY": "Final Quantity"})


# -------------------------------------------------------------------
# Charts (mirrors the live-tracker's chart builders)
# -------------------------------------------------------------------
def make_bar_chart(df: pd.DataFrame, n: int = 30) -> go.Figure:
    plot_df = (
        df.dropna(subset=["%CHNG"])
        .sort_values("%CHNG", ascending=False)
        .head(n)
        .sort_values("%CHNG", ascending=True)
    )
    colors = ["#2ecc71" if v >= 0 else "#e74c3c" for v in plot_df["%CHNG"]]
    fig = go.Figure(
        go.Bar(
            x=plot_df["%CHNG"],
            y=plot_df["SYMBOL"],
            orientation="h",
            marker_color=colors,
            text=[f"{v:+.2f}%" for v in plot_df["%CHNG"]],
            textposition="outside",
            hovertemplate="%{y}: %{x:.2f}%<extra></extra>",
        )
    )
    fig.update_layout(
        title=f"Premarket Movement — Top {n} by Score",
        xaxis_title="% Change (Premarket vs Prev Close)",
        height=max(500, 22 * len(plot_df)),
        margin=dict(l=10, r=80, t=50, b=40),
        showlegend=False,
    )
    fig.add_vline(x=0, line_color="black", line_width=1)
    return fig


def make_donut_chart(df: pd.DataFrame) -> go.Figure:
    up = int((df["%CHNG"] > 0).sum())
    down = int((df["%CHNG"] < 0).sum())
    flat = int((df["%CHNG"] == 0).sum())
    values, labels, colors = [], [], []
    for v, l, c in zip(
        [up, down, flat],
        [f"Up ({up})", f"Down ({down})", f"Flat ({flat})"],
        ["#2ecc71", "#e74c3c", "#95a5a6"],
    ):
        if v > 0:
            values.append(v)
            labels.append(l)
            colors.append(c)
    fig = go.Figure(go.Pie(values=values, labels=labels, hole=0.5, marker_colors=colors))
    fig.update_layout(title="Market Breadth", height=400, margin=dict(l=10, r=10, t=50, b=10))
    return fig


# -------------------------------------------------------------------
# UI
# -------------------------------------------------------------------
uploaded_file = st.file_uploader(
    "Upload your Pre-Open CSV file (MW-Pre-Open-Market-*.csv)", type=["csv"]
)

if uploaded_file is not None:
    raw_df = pd.read_csv(uploaded_file)
    df = clean_columns(raw_df)

    numeric_cols = [
        "%CHNG", "FINAL QUANTITY", "VALUE (₹ Crores)", "CHNG",
        "IEP", "PREV. CLOSE", "52W H", "52W L", "FFM CAP (₹ Crores)",
    ]
    df = coerce_numeric(df, numeric_cols)
    df = df.dropna(subset=["%CHNG", "FINAL QUANTITY", "VALUE (₹ Crores)"])
    df = add_signals(df)
    df = df.sort_values(by="Score")

    # --- Summary metrics ---
    total = len(df)
    up = int((df["%CHNG"] > 0).sum())
    down = int((df["%CHNG"] < 0).sum())
    flat = int((df["%CHNG"] == 0).sum())

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total stocks", total)
    m2.metric("Up", up, f"{up/total*100:.1f}%" if total else "0%")
    m3.metric("Down", down, f"{down/total*100:.1f}%" if total else "0%")
    m4.metric("Flat", flat)

    # --- Ranked summary table (Rank / Combined Score / Comment) ---
    st.subheader("🏅 Ranked Summary")
    st.code(
        "Score = Rank(%CHNG) + Rank(Final Quantity) + Rank(Value ₹ Cr)\n(Lower total score = Better)",
        language=None,
    )
    summary_n = st.slider("Rows to show", 5, 30, 10, key="summary_rows")
    summary_table = build_ranked_summary_table(df, n=summary_n)
    st.dataframe(
        summary_table.round(2),
        use_container_width=True,
        hide_index=True,
    )

    # --- Charts ---
    chart_col1, chart_col2 = st.columns([3, 1])
    with chart_col1:
        st.plotly_chart(make_bar_chart(df), use_container_width=True)
    with chart_col2:
        st.plotly_chart(make_donut_chart(df), use_container_width=True)

    # --- Filters ---
    st.subheader("🔍 Filters")
    col1, col2, col3 = st.columns(3)
    with col1:
        min_pchg = st.slider("%CHNG Minimum", -1.0, 5.0, 0.5, 0.1)
    with col2:
        min_qty = st.slider("Min Final Quantity", 1000, 400000, 30000, 1000)
    with col3:
        min_value = st.slider("Min Value (₹ Cr)", 0.0, 50.0, 2.0, 0.5)

    filtered = df[
        (df["%CHNG"] >= min_pchg)
        & (df["FINAL QUANTITY"] >= min_qty)
        & (df["VALUE (₹ Crores)"] >= min_value)
    ]

    display_cols = [
        c for c in [
            "SYMBOL", "%CHNG", "CHNG", "FINAL QUANTITY", "VALUE (₹ Crores)",
            "FFM CAP (₹ Crores)", "DistFrom52WHighPct", "DistFrom52WLowPct",
            "Score",
        ]
        if c in filtered.columns
    ]

    st.subheader(f"🏆 Top Stocks (by Score) - {len(filtered)} matches")
    st.dataframe(filtered.head(20)[display_cols].round(2), use_container_width=True, hide_index=True)

    # --- Watchlist (conviction-weighted, mirrors the live tracker) ---
    st.subheader("🎯 Must-check Watchlist (by conviction-weighted WatchScore)")
    watch_cols = [c for c in display_cols + ["WatchScore", "NearCircuitFlag"] if c in df.columns]
    watchlist_df = df.dropna(subset=["WatchScore"]).sort_values("WatchScore", ascending=False).head(15)
    st.dataframe(watchlist_df[watch_cols].round(2), use_container_width=True, hide_index=True)

    # --- Near-circuit warning ---
    circuit_hits = df[df["NearCircuitFlag"] == True]  # noqa: E712
    if len(circuit_hits) > 0:
        st.warning(f"{len(circuit_hits)} stock(s) showing premarket move ≥9% — verify circuit limit before trading.")
        st.dataframe(circuit_hits[["SYMBOL", "%CHNG"]].round(2), use_container_width=True, hide_index=True)

    # --- Top 5 Recommendation ---
    st.subheader("🔥 Top 5 Recommended Buys")
    st.dataframe(filtered.head(5)[display_cols].round(2), use_container_width=True, hide_index=True)

    # --- Download button ---
    csv = filtered.to_csv(index=False)
    st.download_button("Download Full Ranked Data", csv, "Golden_Combination_Results.csv", "text/csv")

else:
    st.info("👆 Please upload your Pre-Open Market CSV file")
    st.markdown(
        """
        **How to get the file:**
        1. Go to the [NSE Pre-Open Market page](https://www.nseindia.com/market-data/pre-open-market-cotation)
        2. Select your segment (Nifty 50, Nifty Next 50, F&O, etc.)
        3. Click **Download (.csv)** during the 9:00–9:15 AM IST pre-open window
        4. Upload the downloaded `MW-Pre-Open-Market-*.csv` file here
        """
    )

st.caption("Made for quick Pre-Open analysis | Golden Combination Scanner — descriptive data, not investment advice.")
