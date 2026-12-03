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
    page_title="Milestone Contingent Asset Valuation (MCAV) Stock Model",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for clean cards and metrics
st.markdown(
    """
    <style>
    .metric-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px;
        text-align: center;
    }
    .metric-title {
        font-size: 0.85rem;
        color: #475569;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .metric-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0f172a;
        margin: 6px 0;
    }
    .metric-sub {
        font-size: 0.82rem;
        color: #64748b;
    }
    .signal-under {
        background-color: #dcfce7;
        border: 1px solid #86efac;
        color: #166534;
        padding: 12px 16px;
        border-radius: 8px;
        font-weight: 600;
        margin-bottom: 16px;
    }
    .signal-over {
        background-color: #fee2e2;
        border: 1px solid #fca5a5;
        color: #991b1b;
        padding: 12px 16px;
        border-radius: 8px;
        font-weight: 600;
        margin-bottom: 16px;
    }
    .signal-fair {
        background-color: #fef9c3;
        border: 1px solid #fde047;
        color: #854d0e;
        padding: 12px 16px;
        border-radius: 8px;
        font-weight: 600;
        margin-bottom: 16px;
    }
    .legend-box {
        background-color: #f1f5f9;
        border-left: 4px solid #3b82f6;
        padding: 12px 16px;
        border-radius: 6px;
        font-size: 0.9rem;
        color: #1e293b;
        margin-bottom: 20px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def calculate_valuation(cash, debt, shares, p_success, mrv_t, dilution_pct, discount_rate, time_years):
    nav_0 = (cash - debt) / shares if shares > 0 else 0.0
    dilution_cost_t = nav_0 * dilution_pct
    expected_upside = p_success * mrv_t
    expected_dilution = (1.0 - p_success) * dilution_cost_t
    net_expected_t = expected_upside - expected_dilution
    discount_factor = (1.0 + discount_rate) ** time_years
    pv_catalyst = net_expected_t / discount_factor if discount_factor > 0 else 0.0
    fair_value_0 = nav_0 + pv_catalyst
    bull_target = nav_0 + mrv_t
    downside_floor = max(0.0, nav_0 - dilution_cost_t)
    return {
        "nav_0": nav_0,
        "dilution_cost_t": dilution_cost_t,
        "expected_upside": expected_upside,
        "expected_dilution": expected_dilution,
        "net_expected_t": net_expected_t,
        "discount_factor": discount_factor,
        "pv_catalyst": pv_catalyst,
        "fair_value_0": fair_value_0,
        "bull_target": bull_target,
        "downside_floor": downside_floor,
    }


def fetch_yahoo_data(ticker_symbol):
    if not HAS_YF:
        return None, "yfinance is not installed. Please check requirements.txt."
    clean_ticker = ticker_symbol.strip().upper()
    if not clean_ticker:
        return None, "Please enter a ticker symbol first."
    try:
        tk = yf.Ticker(clean_ticker)
        info = tk.info or {}

        price = (
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or info.get("previousClose")
        )
        if price is None:
            hist = tk.history(period="5d")
            if not hist.empty:
                price = float(hist["Close"].iloc[-1])

        total_cash = info.get("totalCash")
        total_debt = info.get("totalDebt")
        shares = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")

        # Fallback to quarterly balance sheet if info fields are missing
        if total_cash is None or total_debt is None:
            q_bs = tk.quarterly_balance_sheet
            if q_bs is not None and not q_bs.empty:
                latest_col = q_bs.columns[0]
                if total_cash is None:
                    for key in ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]:
                        if key in q_bs.index and pd.notna(q_bs.loc[key, latest_col]):
                            total_cash = float(q_bs.loc[key, latest_col])
                            break
                if total_debt is None:
                    for key in ["Total Debt", "Long Term Debt", "Current Debt"]:
                        if key in q_bs.index and pd.notna(q_bs.loc[key, latest_col]):
                            total_debt = float(q_bs.loc[key, latest_col])
                            break

        if price is None and total_cash is None and shares is None:
            return None, f"Could not find market or balance sheet data for '{clean_ticker}'."

        return {
            "ticker": clean_ticker,
            "name": info.get("shortName") or info.get("longName") or clean_ticker,
            "price": float(price) if price is not None else 0.0,
            "cash": float(total_cash) if total_cash is not None else 0.0,
            "debt": float(total_debt) if total_debt is not None else 0.0,
            "shares": float(shares) if shares is not None else 1_000_000.0,
        }, None
    except Exception as e:
        return None, f"Error fetching '{clean_ticker}': {str(e)}"


# Initialize Session State with neutral blank defaults
if "ticker" not in st.session_state:
    st.session_state.ticker = ""
if "company_name" not in st.session_state:
    st.session_state.company_name = ""
if "current_price" not in st.session_state:
    st.session_state.current_price = 0.0
if "cash" not in st.session_state:
    st.session_state.cash = 10_000_000.0
if "debt" not in st.session_state:
    st.session_state.debt = 0.0
if "shares" not in st.session_state:
    st.session_state.shares = 5_000_000.0

if "watchlist_df" not in st.session_state:
    st.session_state.watchlist_df = pd.DataFrame(
        [
            {
                "Ticker": "BYAH",
                "Milestone": "North America & AI Skincare Contracts",
                "Current Price ($)": 2.36,
                "Cash ($)": 5657495.0,
                "Debt ($)": 186331.0,
                "Shares": 2298000.0,
                "P_success (%)": 50.0,
                "MRV_t ($/sh)": 2.61,
                "Dilution Haircut (%)": 70,
                "Time (Yrs)": 1.0,
                "Discount Rate (%)": 15.0,
            },
            {
                "Ticker": "RKLB",
                "Milestone": "Neutron First Launch & Backlog Scale",
                "Current Price ($)": 25.00,
                "Cash ($)": 500000000.0,
                "Debt ($)": 400000000.0,
                "Shares": 500000000.0,
                "P_success (%)": 75.0,
                "MRV_t ($/sh)": 38.00,
                "Dilution Haircut (%)": 20,
                "Time (Yrs)": 1.0,
                "Discount Rate (%)": 12.0,
            },
        ]
    )

# Sidebar Controls
with st.sidebar:
    st.header("1. Live Ticker Lookup")
    col_t1, col_t2 = st.columns([2.2, 1])
    with col_t1:
        ticker_input = st.text_input(
            "Ticker Symbol",
            value=st.session_state.ticker,
            placeholder="e.g., BYAH, RKLB, MRNA",
            label_visibility="collapsed",
        )
    with col_t2:
        fetch_btn = st.button("Fetch", use_container_width=True)

    if fetch_btn:
        with st.spinner("Fetching Yahoo Finance data..."):
            fetched, err = fetch_yahoo_data(ticker_input)
            if err:
                st.error(err)
            else:
                st.session_state.ticker = fetched["ticker"]
                st.session_state.company_name = fetched["name"]
                st.session_state.current_price = fetched["price"]
                if fetched["cash"] > 0:
                    st.session_state.cash = fetched["cash"]
                st.session_state.debt = fetched["debt"]
                if fetched["shares"] > 0:
                    st.session_state.shares = fetched["shares"]
                st.success(f"Loaded {fetched['ticker']}")
                st.rerun()

    st.divider()
    st.header("2. Balance Sheet Floor (NAV₀)")
    current_price = st.number_input(
        "Current Market Price P₀ ($)",
        min_value=0.0,
        value=float(st.session_state.current_price),
        step=0.10,
        format="%.2f",
    )
    cash = st.number_input(
        "Cash & Short-Term Investments ($)",
        min_value=0.0,
        value=float(st.session_state.cash),
        step=500_000.0,
        format="%.0f",
    )
    debt = st.number_input(
        "Total Debt ($)",
        min_value=0.0,
        value=float(st.session_state.debt),
        step=100_000.0,
        format="%.0f",
    )
    shares = st.number_input(
        "Diluted Shares Outstanding",
        min_value=1.0,
        value=float(st.session_state.shares),
        step=100_000.0,
        format="%.0f",
    )

    st.divider()
    st.header("3. Milestone & Risk Inputs")
    p_success_pct = st.slider(
        "Milestone Success Odds (P_success,t)",
        min_value=5,
        max_value=95,
        value=50,
        step=5,
        format="%d%%",
    )
    mrv_t = st.number_input(
        "Milestone Re-Valuation Upside MRV_t ($/sh)",
        min_value=0.0,
        value=5.00,
        step=0.25,
        format="%.2f",
        help="Incremental per-share upside added above NAV₀ if the milestone succeeds.",
    )
    dilution_step = st.select_slider(
        "Failure Dilution Haircut (D% of NAV₀)",
        options=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        value=50,
        format_func=lambda x: f"{x}%",
    )
    time_years = st.number_input(
        "Time to Milestone t (Years)",
        min_value=0.1,
        max_value=10.0,
        value=1.0,
        step=0.25,
        format="%.2f",
    )
    discount_pct = st.slider(
        "Annual Discount Rate (r)",
        min_value=5,
        max_value=30,
        value=15,
        step=1,
        format="%d%%",
    )

# Main Header & Clean LaTeX Formula Display
st.title("📈 Milestone Re-Valuation (MCAV) Stock Model")
st.caption(
    "A real-options valuation framework for clinical biotechs, startups, and contract-driven growth stocks."
)

st.latex(
    r"	ext{Fair Value}_0 = 	ext{NAV}_0 + rac{(P_{	ext{success}, t} 	imes 	ext{MRV}_t) - ((1 - P_{	ext{success}, t}) 	imes (	ext{NAV}_0 	imes D\%))}{(1 + r)^t}"
)

st.markdown(
    """
    <div class="legend-box">
        <strong>Formula Guide:</strong>
        &nbsp;<code>NAV₀</code> = Net Cash Floor per share today &nbsp;|&nbsp;
        <code>P_success,t</code> = Odds of hitting milestone at time <i>t</i> &nbsp;|&nbsp;
        <code>MRV_t</code> = Incremental upside ($/sh) if milestone succeeds &nbsp;|&nbsp;
        <code>D%</code> = Dilution haircut (% of NAV₀ lost on failure) &nbsp;|&nbsp;
        <code>r</code> = Annual discount rate &nbsp;|&nbsp;
        <code>t</code> = Years to milestone
    </div>
    """,
    unsafe_allow_html=True,
)

# Tabs
tab_single, tab_watchlist, tab_rubric = st.tabs(
    ["🎯 Single-Stock Analyzer", "📊 Multi-Stock Comparison Watchlist", "📘 Dilution Haircut Rubric"]
)

with tab_single:
    display_ticker = ticker_input.strip().upper() or st.session_state.ticker or "Custom Stock"
    header_label = (
        f"{st.session_state.company_name} ({display_ticker})"
        if st.session_state.company_name and display_ticker == st.session_state.ticker
        else display_ticker
    )
    st.subheader(f"Valuation Output: {header_label}")

    res = calculate_valuation(
        cash=cash,
        debt=debt,
        shares=shares,
        p_success=p_success_pct / 100.0,
        mrv_t=mrv_t,
        dilution_pct=dilution_step / 100.0,
        discount_rate=discount_pct / 100.0,
        time_years=time_years,
    )

    # Valuation Signal Banner
    if current_price > 0:
        diff_pct = ((res["fair_value_0"] - current_price) / current_price) * 100.0
        if diff_pct >= 10.0:
            st.markdown(
                f'<div class="signal-under">🟢 UNDERVALUED SIGNAL: Fair Value₀ (${res["fair_value_0"]:.2f}) is +{diff_pct:.1f}% above Current Market Price P₀ (${current_price:.2f}).</div>',
                unsafe_allow_html=True,
            )
        elif diff_pct <= -10.0:
            st.markdown(
                f'<div class="signal-over">🔴 OVERVALUED SIGNAL: Fair Value₀ (${res["fair_value_0"]:.2f}) is {diff_pct:.1f}% below Current Market Price P₀ (${current_price:.2f}).</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="signal-fair">🟡 FAIRLY PRICED: Fair Value₀ (${res["fair_value_0"]:.2f}) is within ±10% ({diff_pct:+.1f}%) of Current Market Price P₀ (${current_price:.2f}).</div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("Enter a Current Market Price P₀ in the sidebar (or fetch a ticker) to see the Buy/Overvalued comparison signal.")

    # Three-Scenario Dashboard
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">1. Net Cash Floor (NAV₀)</div>
                <div class="metric-value">${res['nav_0']:.2f}</div>
                <div class="metric-sub">Balance sheet anchor today</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="metric-card" style="border: 2px solid #3b82f6; background-color: #eff6ff;">
                <div class="metric-title" style="color: #1d4ed8;">2. Fair Value₀</div>
                <div class="metric-value" style="color: #1e3a8a;">${res['fair_value_0']:.2f}</div>
                <div class="metric-sub">Risk-adjusted intrinsic value</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">3. Bull Target (100% Hit)</div>
                <div class="metric-value" style="color: #15803d;">${res['bull_target']:.2f}</div>
                <div class="metric-sub">NAV₀ + full MRV_t upside</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">4. Downside Floor (Miss)</div>
                <div class="metric-value" style="color: #b91c1c;">${res['downside_floor']:.2f}</div>
                <div class="metric-sub">NAV₀ minus {dilution_step}% dilution</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")

    # Heavy-Lifting Split Bar
    if res["fair_value_0"] > 0:
        nav_weight = max(0.0, min(100.0, (res["nav_0"] / res["fair_value_0"]) * 100.0))
        catalyst_weight = 100.0 - nav_weight
        st.markdown(
            f"**Heavy-Lifting Breakdown:** `{nav_weight:.1f}%` Hard Cash Floor (`NAV₀`) &nbsp;|&nbsp; `{catalyst_weight:.1f}%` Future Milestone Gains (`PV of Catalyst`)"
        )
        st.progress(int(round(nav_weight)))

    st.divider()

    # Step-by-Step Math & Sensitivity Matrix
    col_left, col_right = st.columns([1, 1.2])

    with col_left:
        st.subheader("Step-by-Step Calculation")
        steps_df = pd.DataFrame(
            [
                {"Component": "Baseline Net Cash Floor (NAV₀)", "Value ($/sh)": f"${res['nav_0']:.2f}"},
                {"Component": f"Failure Dilution Cost (NAV₀ × {dilution_step}%)", "Value ($/sh)": f"${res['dilution_cost_t']:.2f}"},
                {"Component": f"Expected Bull Upside ({p_success_pct}% × MRV_t)", "Value ($/sh)": f"+${res['expected_upside']:.2f}"},
                {"Component": f"Expected Bear Dilution ({100 - p_success_pct}% × Cost)", "Value ($/sh)": f"-${res['expected_dilution']:.2f}"},
                {"Component": f"Net Expected Catalyst Value at t = {time_years}y", "Value ($/sh)": f"${res['net_expected_t']:.2f}"},
                {"Component": f"Present Value of Catalyst (discounted @ {discount_pct}%)", "Value ($/sh)": f"${res['pv_catalyst']:.2f}"},
                {"Component": "Final Risk-Adjusted Fair Value₀", "Value ($/sh)": f"${res['fair_value_0']:.2f}"},
            ]
        )
        st.table(steps_df)

        if st.button("➕ Add Current Stock to Watchlist", use_container_width=True):
            new_row = pd.DataFrame(
                [
                    {
                        "Ticker": display_ticker,
                        "Milestone": "Custom Milestone",
                        "Current Price ($)": current_price,
                        "Cash ($)": cash,
                        "Debt ($)": debt,
                        "Shares": shares,
                        "P_success (%)": float(p_success_pct),
                        "MRV_t ($/sh)": mrv_t,
                        "Dilution Haircut (%)": int(dilution_step),
                        "Time (Yrs)": time_years,
                        "Discount Rate (%)": float(discount_pct),
                    }
                ]
            )
            st.session_state.watchlist_df = pd.concat(
                [st.session_state.watchlist_df, new_row], ignore_index=True
            )
            st.success(f"Added {display_ticker} to the Multi-Stock Comparison Watchlist!")

    with col_right:
        st.subheader("Sensitivity Matrix: Fair Value₀ ($/sh)")
        st.caption("Rows = Milestone Success Odds (P_success,t) | Columns = Dilution Haircut (D%)")
        prob_grid = [20, 35, 50, 65, 80]
        dil_grid = [20, 40, 60, 80]
        matrix_data = {}
        for d_val in dil_grid:
            col_vals = []
            for p_val in prob_grid:
                sim = calculate_valuation(
                    cash=cash,
                    debt=debt,
                    shares=shares,
                    p_success=p_val / 100.0,
                    mrv_t=mrv_t,
                    dilution_pct=d_val / 100.0,
                    discount_rate=discount_pct / 100.0,
                    time_years=time_years,
                )
                col_vals.append(f"${sim['fair_value_0']:.2f}")
            matrix_data[f"D% = {d_val}%"] = col_vals
        sens_df = pd.DataFrame(matrix_data, index=[f"P = {p}%" for p in prob_grid])
        st.dataframe(sens_df, use_container_width=True)

with tab_watchlist:
    st.subheader("Multi-Stock Comparison Watchlist")
    st.caption("Edit cells directly below, refresh live prices from Yahoo Finance, or export/import your watchlist via CSV.")

    btn_col1, btn_col2, btn_col3 = st.columns([1.2, 1.2, 2])
    with btn_col1:
        if st.button("🔄 Refresh All Live Prices", use_container_width=True):
            if not HAS_YF:
                st.error("yfinance is not installed.")
            else:
                updated_df = st.session_state.watchlist_df.copy()
                for idx, row in updated_df.iterrows():
                    tk_sym = str(row["Ticker"]).strip()
                    if tk_sym:
                        fetched, err = fetch_yahoo_data(tk_sym)
                        if fetched and fetched["price"] > 0:
                            updated_df.at[idx, "Current Price ($)"] = fetched["price"]
                st.session_state.watchlist_df = updated_df
                st.success("Prices refreshed!")
                st.rerun()

    with btn_col2:
        csv_bytes = st.session_state.watchlist_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Export Watchlist CSV",
            data=csv_bytes,
            file_name="mcav_watchlist.csv",
            mime="text/csv",
            use_container_width=True,
        )

    with btn_col3:
        uploaded_csv = st.file_uploader("Upload Watchlist CSV", type=["csv"], label_visibility="collapsed")
        if uploaded_csv is not None:
            try:
                loaded_df = pd.read_csv(uploaded_csv)
                st.session_state.watchlist_df = loaded_df
                st.success("Watchlist imported!")
            except Exception as e:
                st.error(f"Could not read CSV: {e}")

    edited_df = st.data_editor(
        st.session_state.watchlist_df,
        num_rows="dynamic",
        use_container_width=True,
        key="watchlist_editor",
    )
    st.session_state.watchlist_df = edited_df

    # Compute Ranked Results
    if not edited_df.empty:
        results_rows = []
        for _, r in edited_df.iterrows():
            calc = calculate_valuation(
                cash=float(r.get("Cash ($)", 0.0)),
                debt=float(r.get("Debt ($)", 0.0)),
                shares=max(1.0, float(r.get("Shares", 1.0))),
                p_success=float(r.get("P_success (%)", 50.0)) / 100.0,
                mrv_t=float(r.get("MRV_t ($/sh)", 0.0)),
                dilution_pct=float(r.get("Dilution Haircut (%)", 50.0)) / 100.0,
                discount_rate=float(r.get("Discount Rate (%)", 15.0)) / 100.0,
                time_years=float(r.get("Time (Yrs)", 1.0)),
            )
            curr_p = float(r.get("Current Price ($)", 0.0))
            upside_pct = ((calc["fair_value_0"] - curr_p) / curr_p * 100.0) if curr_p > 0 else 0.0
            results_rows.append(
                {
                    "Ticker": r.get("Ticker", ""),
                    "Milestone": r.get("Milestone", ""),
                    "NAV₀ Floor ($)": round(calc["nav_0"], 2),
                    "Current Price P₀ ($)": round(curr_p, 2),
                    "Fair Value₀ ($)": round(calc["fair_value_0"], 2),
                    "Bull Target ($)": round(calc["bull_target"], 2),
                    "Downside Floor ($)": round(calc["downside_floor"], 2),
                    "Implied Edge (%)": round(upside_pct, 1),
                }
            )

        ranked_df = pd.DataFrame(results_rows).sort_values(by="Implied Edge (%)", ascending=False)
        st.subheader("Ranked Valuation Summary")
        st.dataframe(ranked_df, use_container_width=True, hide_index=True)

        st.subheader("Visual Comparison: NAV₀ Floor vs. Current Price vs. Fair Value₀")
        chart_df = ranked_df.set_index("Ticker")[
            ["NAV₀ Floor ($)", "Current Price P₀ ($)", "Fair Value₀ ($)"]
        ]
        st.bar_chart(chart_df)

with tab_rubric:
    st.subheader("10% Step Failure Dilution Haircut (D%) Rubric")
    st.markdown(
        "Use this rubric to select **D%** based on the company's **cash runway** and **historical share issuance habits** in its 10-K/10-Q:"
    )
    rubric_df = pd.DataFrame(
        [
            {
                "D% Step": "10% – 20%",
                "Company Profile": "Fortress Balance Sheet / High-Multiple Leader",
                "Runway & Dilution Criteria": "3+ years of cash runway, low burn, or high market cap relative to cash needs (minimal dilution if delayed).",
            },
            {
                "D% Step": "30% – 40%",
                "Company Profile": "Healthy Clinical / Growth Firm",
                "Runway & Dilution Criteria": "1.5–2.5 years of cash left; history of clean institutional offerings without heavy warrants.",
            },
            {
                "D% Step": "50% – 60%",
                "Company Profile": "Average Pre-Readout Biotech / Startup",
                "Runway & Dilution Criteria": "1–1.5 years of cash; will need to raise money within 6–12 months of a miss at a standard 25%–35% discount.",
            },
            {
                "D% Step": "70% – 80%",
                "Company Profile": "Tight Runway / Serial Diluter",
                "Runway & Dilution Criteria": "Under 12 months of cash remaining, high burn rate, or history of discounted PIPEs and heavy warrant coverage.",
            },
            {
                "D% Step": "90% – 100%",
                "Company Profile": "Single-Asset / Existential Risk",
                "Runway & Dilution Criteria": "One-product micro-cap with <6 months of cash; a trial miss likely triggers reverse splits or near-total wipeout.",
            },
        ]
    )
    st.table(rubric_df)
