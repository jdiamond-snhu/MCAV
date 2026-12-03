import streamlit as st
import pandas as pd
import numpy as np

try:
    import yfinance as yf
    HAS_YF = True
except ImportError:
    yf = None
    HAS_YF = False

st.set_page_config(
    page_title="MCAV | Milestone Catalyst & Asset Valuation",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------
# Custom CSS for clean cards & typography
# ---------------------------------------------------------
st.markdown(
    """
    <style>
    .metric-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px 18px;
        margin-bottom: 10px;
    }
    .metric-card-highlight {
        background-color: #eff6ff;
        border: 2px solid #2563eb;
        border-radius: 10px;
        padding: 16px 18px;
        margin-bottom: 10px;
    }
    .metric-label {
        font-size: 0.85rem;
        font-weight: 600;
        color: #475569;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    .metric-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0f172a;
        margin: 4px 0;
    }
    .metric-sub {
        font-size: 0.82rem;
        color: #64748b;
    }
    .formula-box {
        background-color: #f8fafc;
        border-left: 4px solid #2563eb;
        border-radius: 6px;
        padding: 14px 20px;
        margin: 10px 0 18px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------
def compute_mcav(nav0, p_success, mrv_t, d_pct, r, t):
    """Core Milestone Catalyst & Asset Valuation (MCAV) calculation."""
    bull_target = nav0 + mrv_t
    dilution_cost = nav0 * d_pct
    downside_floor = nav0 - dilution_cost

    expected_upside = p_success * mrv_t
    expected_dilution_drag = (1.0 - p_success) * dilution_cost
    net_expected_future = expected_upside - expected_dilution_drag

    discount_factor = (1.0 + r) ** t
    pv_milestone = net_expected_future / discount_factor
    fair_value_0 = nav0 + pv_milestone

    return {
        "nav0": nav0,
        "bull_target": bull_target,
        "dilution_cost": dilution_cost,
        "downside_floor": downside_floor,
        "expected_upside": expected_upside,
        "expected_dilution_drag": expected_dilution_drag,
        "net_expected_future": net_expected_future,
        "discount_factor": discount_factor,
        "pv_milestone": pv_milestone,
        "fair_value_0": fair_value_0,
    }


def fetch_yahoo_data(ticker_symbol):
    """Fetch live price, cash, debt, and diluted share count from Yahoo Finance."""
    if not HAS_YF:
        return None, "yfinance is not installed. Ensure requirements.txt is in the root folder."
    sym = ticker_symbol.strip().upper()
    if not sym:
        return None, "Please enter a ticker symbol first."
    try:
        tk = yf.Ticker(sym)
        info = tk.info or {}
        price = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
        cash = info.get("totalCash")
        debt = info.get("totalDebt")
        shares = info.get("sharesOutstanding")
        name = info.get("shortName") or info.get("longName") or sym

        # Fallback to balance sheet if info fields are missing
        if cash is None or debt is None:
            bs = tk.quarterly_balance_sheet
            if bs is None or bs.empty:
                bs = tk.balance_sheet
            if bs is not None and not bs.empty:
                latest_col = bs.columns[0]
                if cash is None:
                    for key in ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]:
                        if key in bs.index and pd.notna(bs.loc[key, latest_col]):
                            cash = float(bs.loc[key, latest_col])
                            break
                if debt is None:
                    for key in ["Total Debt", "Long Term Debt"]:
                        if key in bs.index and pd.notna(bs.loc[key, latest_col]):
                            debt = float(bs.loc[key, latest_col])
                            break

        if price is None and cash is None and shares is None:
            return None, f"Could not find market or balance sheet data for '{sym}'."

        return {
            "ticker": sym,
            "name": name,
            "price": float(price) if price is not None else 0.0,
            "cash_m": round(float(cash) / 1e6, 2) if cash is not None else 0.0,
            "debt_m": round(float(debt) / 1e6, 2) if debt is not None else 0.0,
            "shares_m": round(float(shares) / 1e6, 3) if shares is not None else 0.0,
        }, None
    except Exception as e:
        return None, f"Error fetching '{sym}': {e}"


# ---------------------------------------------------------
# Initialize Session State (All Neutral / Blank Defaults)
# ---------------------------------------------------------
DEFAULT_STATE = {
    "ticker": "",
    "company_name": "",
    "current_price": 0.00,
    "cash_m": 0.00,
    "debt_m": 0.00,
    "shares_m": 0.00,
    "milestone_desc": "",
    "p_success_pct": 50,
    "mrv_t": 0.00,
    "d_pct_step": 50,
    "r_pct": 15,
    "t_years": 1.0,
}

for key, val in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = val


def reset_all_inputs():
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = v


# ---------------------------------------------------------
# Sidebar Inputs (Sections 1, 2, and 3)
# ---------------------------------------------------------
with st.sidebar:
    st.title("📊 MCAV Inputs")
    st.button("🔄 Reset All Sections", on_click=reset_all_inputs, use_container_width=True)

    st.divider()
    # --- SECTION 1: Ticker & Balance Sheet (NAV_0) ---
    st.subheader("1. Ticker & Balance Sheet (NAV₀)")
    col_tk, col_btn = st.columns([2, 1])
    with col_tk:
        ticker_input = st.text_input(
            "Ticker Symbol",
            key="ticker",
            placeholder="e.g., RKLB, MRNA",
        )
    with col_btn:
        st.markdown("<div style='margin-top: 28px;'></div>", unsafe_allow_html=True)
        fetch_clicked = st.button("Fetch", use_container_width=True)

    if fetch_clicked:
        with st.spinner("Fetching Yahoo Finance data..."):
            data, err = fetch_yahoo_data(ticker_input)
            if err:
                st.error(err)
            elif data:
                st.session_state["company_name"] = data["name"]
                st.session_state["current_price"] = data["price"]
                st.session_state["cash_m"] = data["cash_m"]
                st.session_state["debt_m"] = data["debt_m"]
                st.session_state["shares_m"] = data["shares_m"]
                st.success(f"Loaded {data['name']}")

    current_price = st.number_input(
        "Current Market Price P₀ ($)",
        min_value=0.0,
        step=0.10,
        format="%.2f",
        key="current_price",
    )
    cash_m = st.number_input(
        "Cash & Short-Term Investments ($M)",
        min_value=0.0,
        step=0.50,
        format="%.2f",
        key="cash_m",
    )
    debt_m = st.number_input(
        "Total Debt ($M)",
        min_value=0.0,
        step=0.50,
        format="%.2f",
        key="debt_m",
    )
    shares_m = st.number_input(
        "Fully Diluted Shares (Millions)",
        min_value=0.0,
        step=0.10,
        format="%.3f",
        key="shares_m",
    )

    nav0 = ((cash_m - debt_m) / shares_m) if shares_m > 0 else 0.0
    st.info(f"**Calculated NAV₀:** ${nav0:,.2f} / share")

    st.divider()
    # --- SECTION 2: Milestone Catalyst & Upside (MRV_t) ---
    st.subheader("2. Milestone & Upside (MRVₜ)")
    milestone_desc = st.text_input(
        "Next Significant Milestone",
        key="milestone_desc",
        placeholder="e.g., Phase 3 readout, Commercial contract",
    )
    p_success_pct = st.slider(
        "Milestone Success Odds (P_success,t %)",
        min_value=0,
        max_value=100,
        step=5,
        key="p_success_pct",
    )
    mrv_t = st.number_input(
        "Milestone Re-Valuation Upside MRVₜ ($/sh)",
        min_value=0.0,
        step=0.25,
        format="%.2f",
        key="mrv_t",
        help="Incremental per-share value added ABOVE NAV₀ if the milestone succeeds.",
    )

    st.divider()
    # --- SECTION 3: Dilution Risk & Time Discounting ---
    st.subheader("3. Dilution Haircut & Time")
    d_pct_step = st.select_slider(
        "Failure Dilution Haircut (D% of NAV₀)",
        options=[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        key="d_pct_step",
        help="10% steps: 10-20% Fortress cash, 50-60% Standard biotech, 70-90% Tight runway/serial diluter.",
    )
    r_pct = st.slider(
        "Annual Discount Rate r (%)",
        min_value=5,
        max_value=30,
        step=1,
        key="r_pct",
    )
    t_years = st.number_input(
        "Time to Milestone t (Years)",
        min_value=0.05,
        max_value=10.0,
        step=0.25,
        format="%.2f",
        key="t_years",
        help="0.25 = 3 mos, 0.50 = 6 mos, 1.00 = 1 yr.",
    )


# ---------------------------------------------------------
# Main Header & Readable LaTeX Formula Display
# ---------------------------------------------------------
display_title = st.session_state["ticker"].strip().upper()
company_sub = st.session_state["company_name"].strip()

if display_title:
    header_text = f"📈 Milestone Catalyst & Asset Valuation — {display_title}"
    if company_sub and company_sub.upper() != display_title:
        header_text += f" ({company_sub})"
else:
    header_text = "📈 Milestone Catalyst & Asset Valuation (MCAV)"

st.title(header_text)
if milestone_desc.strip():
    st.caption(f"**Target Catalyst:** {milestone_desc.strip()}")

with st.container():
    st.markdown('<div class="formula-box">', unsafe_allow_html=True)
    st.latex(
        r"	ext{Fair Value}_0 = 	ext{NAV}_0 + rac{(P_{	ext{success}, t} 	imes 	ext{MRV}_t) - \left((1 - P_{	ext{success}, t}) 	imes (	ext{NAV}_0 	imes D\%)
ight)}{(1 + r)^t}"
    )
    st.markdown(
        """
        **Variable Legend:**  
        • **NAV₀** = Net Cash / Asset Floor per share today &nbsp;|&nbsp;
        **P_success,t** = Probability milestone hits &nbsp;|&nbsp;
        **MRVₜ** = Milestone Re-Valuation (upside added above NAV₀)  
        • **D%** = Failure Dilution Haircut (% of NAV₀ lost in rescue raise) &nbsp;|&nbsp;
        **r** = Annual discount rate &nbsp;|&nbsp;
        **t** = Time to milestone (years)
        """
    )
    st.markdown("</div>", unsafe_allow_html=True)


# ---------------------------------------------------------
# Tabs: Single-Stock Analyzer & Multi-Stock Watchlist
# ---------------------------------------------------------
tab_single, tab_watchlist = st.tabs(["🔍 Single-Stock Analyzer", "📋 Multi-Stock Watchlist"])

with tab_single:
    res = compute_mcav(
        nav0=nav0,
        p_success=p_success_pct / 100.0,
        mrv_t=mrv_t,
        d_pct=d_pct_step / 100.0,
        r=r_pct / 100.0,
        t=t_years,
    )

    # Top 4 Scenario Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">1. NAV₀ Cash Floor</div>
                <div class="metric-value">${res['nav0']:,.2f}</div>
                <div class="metric-sub">Net cash per share today</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        diff_str = ""
        if current_price > 0:
            upside_pct = ((res["fair_value_0"] - current_price) / current_price) * 100
            sign = "+" if upside_pct >= 0 else ""
            diff_str = f"{sign}{upside_pct:.1f}% vs. P₀ (${current_price:,.2f})"
        else:
            diff_str = "Enter P₀ to compare vs. market"
        st.markdown(
            f"""
            <div class="metric-card-highlight">
                <div class="metric-label">2. Fair Value₀ (Risk-Adjusted)</div>
                <div class="metric-value">${res['fair_value_0']:,.2f}</div>
                <div class="metric-sub">{diff_str}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">3. Bull Target (100% Hit)</div>
                <div class="metric-value">${res['bull_target']:,.2f}</div>
                <div class="metric-sub">NAV₀ + MRVₜ (${mrv_t:,.2f})</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">4. Downside Floor (Miss)</div>
                <div class="metric-value">${res['downside_floor']:,.2f}</div>
                <div class="metric-sub">NAV₀ − {d_pct_step}% dilution (-${res['dilution_cost']:,.2f})</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Valuation Signal Banner
    if current_price > 0:
        margin_pct = ((res["fair_value_0"] - current_price) / current_price) * 100
        if margin_pct >= 15:
            st.success(
                f"**UNDERVALUED SIGNAL (+{margin_pct:.1f}% Margin of Safety):** Risk-adjusted Fair Value₀ (${res['fair_value_0']:,.2f}) is meaningfully above current market price P₀ (${current_price:,.2f})."
            )
        elif margin_pct <= -15:
            st.warning(
                f"**OVERVALUED / PRICED FOR PERFECTION ({margin_pct:.1f}%):** Current market price P₀ (${current_price:,.2f}) exceeds risk-adjusted Fair Value₀ (${res['fair_value_0']:,.2f})."
            )
        else:
            st.info(
                f"**FAIRLY VALUED ({margin_pct:+.1f}%):** Current market price P₀ (${current_price:,.2f}) closely tracks risk-adjusted Fair Value₀ (${res['fair_value_0']:,.2f})."
            )

    # Heavy-Lifting Split & Step-by-Step Math
    col_left, col_right = st.columns([1, 1])

    with col_left:
        st.subheader("⚖️ Heavy-Lifting Breakdown")
        if res["fair_value_0"] > 0:
            nav_share = max(0.0, min(100.0, (res["nav0"] / res["fair_value_0"]) * 100))
            upside_share = 100.0 - nav_share
            st.write(
                f"**{nav_share:.1f}% Balance Sheet Floor (NAV₀)** vs. **{upside_share:.1f}% Future Milestone Gains**"
            )
            st.progress(int(round(nav_share)))
        else:
            st.write("Enter balance sheet or milestone figures in the sidebar to see the value split.")

        st.markdown("#### Step-by-Step Formula Ledger")
        ledger_df = pd.DataFrame(
            {
                "Component": [
                    "Baseline Cash Anchor (NAV₀)",
                    "Bull Expected Value (P_success × MRVₜ)",
                    "Bear Dilution Drag ((1 − P_success) × (NAV₀ × D%))",
                    "Net Expected Value at Time t",
                    f"Discount Factor (1 + {r_pct}%)^{t_years:.2f}",
                    "Present Value of Milestone Catalyst",
                    "Final Risk-Adjusted Fair Value₀",
                ],
                "Per-Share Value": [
                    f"${res['nav0']:,.2f}",
                    f"+${res['expected_upside']:,.2f}",
                    f"-${res['expected_dilution_drag']:,.2f}",
                    f"${res['net_expected_future']:,.2f}",
                    f"{res['discount_factor']:.3f}x",
                    f"{'+' if res['pv_milestone'] >= 0 else ''}${res['pv_milestone']:,.2f}",
                    f"${res['fair_value_0']:,.2f}",
                ],
            }
        )
        st.dataframe(ledger_df, hide_index=True, use_container_width=True)

    with col_right:
        st.subheader("🎯 Sensitivity Matrix: Success Odds vs. Dilution Haircut")
        st.caption("Shows Fair Value₀ ($/share) across different P_success,t and D% scenarios.")

        p_grid = [20, 35, 50, 65, 80]
        d_grid = [20, 40, 60, 80]
        matrix_data = {}
        for d_val in d_grid:
            col_label = f"D% = {d_val}%"
            matrix_data[col_label] = [
                round(
                    compute_mcav(
                        nav0=nav0,
                        p_success=p_val / 100.0,
                        mrv_t=mrv_t,
                        d_pct=d_val / 100.0,
                        r=r_pct / 100.0,
                        t=t_years,
                    )["fair_value_0"],
                    2,
                )
                for p_val in p_grid
            ]
        sens_df = pd.DataFrame(matrix_data, index=[f"P_success = {p}%" for p in p_grid])
        st.dataframe(sens_df.style.format("${:,.2f}"), use_container_width=True)

        # Bar chart comparing key valuation levels
        st.subheader("📊 Valuation Comparison")
        chart_df = pd.DataFrame(
            {
                "Valuation Level": ["Downside Floor", "NAV₀ Floor", "Current Price P₀", "Fair Value₀", "Bull Target"],
                "Price ($/sh)": [
                    max(0.0, res["downside_floor"]),
                    max(0.0, res["nav0"]),
                    max(0.0, current_price),
                    max(0.0, res["fair_value_0"]),
                    max(0.0, res["bull_target"]),
                ],
            }
        ).set_index("Valuation Level")
        st.bar_chart(chart_df)


with tab_watchlist:
    st.subheader("📋 Multi-Stock Watchlist Comparison")
    st.write("Add tickers below or upload a saved CSV watchlist to rank multiple catalyst stocks side-by-side.")

    if "watchlist_df" not in st.session_state:
        st.session_state["watchlist_df"] = pd.DataFrame(
            columns=[
                "Ticker",
                "Current Price P₀ ($)",
                "NAV₀ ($)",
                "P_success (%)",
                "MRVₜ ($)",
                "Dilution D% (%)",
                "Discount r (%)",
                "Time t (Yrs)",
            ]
        )

    col_w1, col_w2, col_w3 = st.columns([1, 1, 2])
    with col_w1:
        if st.button("➕ Add Current Sidebar Stock", use_container_width=True):
            tk_label = st.session_state["ticker"].strip().upper() or "CUSTOM"
            new_row = pd.DataFrame(
                [
                    {
                        "Ticker": tk_label,
                        "Current Price P₀ ($)": round(current_price, 2),
                        "NAV₀ ($)": round(nav0, 2),
                        "P_success (%)": int(p_success_pct),
                        "MRVₜ ($)": round(mrv_t, 2),
                        "Dilution D% (%)": int(d_pct_step),
                        "Discount r (%)": int(r_pct),
                        "Time t (Yrs)": round(t_years, 2),
                    }
                ]
            )
            st.session_state["watchlist_df"] = pd.concat(
                [st.session_state["watchlist_df"], new_row], ignore_index=True
            )
    with col_w2:
        if st.button("🗑️ Clear Watchlist", use_container_width=True):
            st.session_state["watchlist_df"] = st.session_state["watchlist_df"].iloc[0:0]
    with col_w3:
        uploaded_csv = st.file_uploader("Import Watchlist CSV", type=["csv"], label_visibility="collapsed")
        if uploaded_csv is not None:
            try:
                imported = pd.read_csv(uploaded_csv)
                st.session_state["watchlist_df"] = imported
                st.success("Watchlist CSV loaded!")
            except Exception as e:
                st.error(f"Invalid CSV file: {e}")

    edited_df = st.data_editor(
        st.session_state["watchlist_df"],
        num_rows="dynamic",
        use_container_width=True,
        key="watchlist_editor",
    )
    st.session_state["watchlist_df"] = edited_df

    if not edited_df.empty:
        results_rows = []
        for _, row in edited_df.iterrows():
            try:
                tk = str(row.get("Ticker", "")).upper()
                p0_w = float(row.get("Current Price P₀ ($)", 0) or 0)
                nav_w = float(row.get("NAV₀ ($)", 0) or 0)
                ps_w = float(row.get("P_success (%)", 50) or 0) / 100.0
                mrv_w = float(row.get("MRVₜ ($)", 0) or 0)
                d_w = float(row.get("Dilution D% (%)", 50) or 0) / 100.0
                r_w = float(row.get("Discount r (%)", 15) or 0) / 100.0
                t_w = float(row.get("Time t (Yrs)", 1.0) or 1.0)

                calc = compute_mcav(nav_w, ps_w, mrv_w, d_w, r_w, t_w)
                upside_vs_p0 = ((calc["fair_value_0"] - p0_w) / p0_w * 100) if p0_w > 0 else 0.0

                results_rows.append(
                    {
                        "Ticker": tk,
                        "P₀ ($)": round(p0_w, 2),
                        "NAV₀ ($)": round(nav_w, 2),
                        "Downside ($)": round(calc["downside_floor"], 2),
                        "Fair Value₀ ($)": round(calc["fair_value_0"], 2),
                        "Bull Target ($)": round(calc["bull_target"], 2),
                        "Implied Upside (%)": round(upside_vs_p0, 1),
                    }
                )
            except Exception:
                continue

        if results_rows:
            ranked_df = pd.DataFrame(results_rows).sort_values(by="Implied Upside (%)", ascending=False)
            st.markdown("#### Ranked Watchlist Output")
            st.dataframe(ranked_df, hide_index=True, use_container_width=True)

            st.markdown("#### Watchlist Valuation Chart")
            wl_chart = ranked_df.set_index("Ticker")[["NAV₀ ($)", "P₀ ($)", "Fair Value₀ ($)"]]
            st.bar_chart(wl_chart)

            csv_bytes = edited_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Export Watchlist to CSV",
                data=csv_bytes,
                file_name="mcav_watchlist.csv",
                mime="text/csv",
            )
    else:
        st.info("Your watchlist is currently empty. Use **➕ Add Current Sidebar Stock** or add rows directly in the table above.")
