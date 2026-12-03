import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf

st.set_page_config(
    page_title="Milestone Re-Valuation Stock Model",
    page_icon="📈",
    layout="wide",
)

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------
@st.cache_data(ttl=600)
def fetch_ticker_fundamentals(ticker_symbol: str):
    """Fetch live price, cash, total debt, and shares outstanding from Yahoo Finance."""
    symbol = ticker_symbol.strip().upper()
    if not symbol:
        return None, "Please enter a valid ticker symbol."
    try:
        tk = yf.Ticker(symbol)
        info = tk.info or {}

        # Current Price
        price = (
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or info.get("previousClose")
        )
        if price is None:
            hist = tk.history(period="5d")
            if not hist.empty:
                price = float(hist["Close"].iloc[-1])

        if price is None or price <= 0:
            return None, f"Could not retrieve a valid market price for '{symbol}'."

        # Cash, Debt, and Shares
        total_cash = info.get("totalCash")
        total_debt = info.get("totalDebt")
        shares = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")

        # Fallback to quarterly/annual balance sheet if info fields are missing
        if total_cash is None or total_debt is None or shares is None:
            bs = tk.quarterly_balance_sheet
            if bs is None or bs.empty:
                bs = tk.balance_sheet
            if bs is not None and not bs.empty:
                latest_col = bs.columns[0]
                if total_cash is None:
                    for field in [
                        "Cash Cash Equivalents And Short Term Investments",
                        "Cash And Cash Equivalents",
                        "Cash Financial",
                    ]:
                        if field in bs.index and pd.notna(bs.loc[field, latest_col]):
                            total_cash = float(bs.loc[field, latest_col])
                            break
                if total_debt is None:
                    for field in ["Total Debt", "Long Term Debt And Capital Lease Obligation"]:
                        if field in bs.index and pd.notna(bs.loc[field, latest_col]):
                            total_debt = float(bs.loc[field, latest_col])
                            break
                if shares is None:
                    for field in ["Ordinary Shares Number", "Share Issued"]:
                        if field in bs.index and pd.notna(bs.loc[field, latest_col]):
                            shares = float(bs.loc[field, latest_col])
                            break

        company_name = info.get("shortName") or info.get("longName") or symbol
        return {
            "ticker": symbol,
            "name": company_name,
            "price": round(float(price), 2),
            "cash": float(total_cash or 0.0),
            "debt": float(total_debt or 0.0),
            "shares": max(float(shares or 1.0), 1.0),
        }, None
    except Exception as exc:
        return None, f"Yahoo Finance lookup failed for '{symbol}': {exc}"


def compute_valuation(nav0, p_success, mrv_t, d_pct, r_rate, t_years, current_price):
    """Run the Milestone Re-Valuation Fair Value_0 model."""
    p_fail = 1.0 - p_success
    dilution_cost_t = nav0 * d_pct
    expected_upside_t = p_success * mrv_t
    expected_dilution_t = p_fail * dilution_cost_t
    net_expected_t = expected_upside_t - expected_dilution_t
    discount_factor = (1.0 + r_rate) ** t_years
    pv_milestone = net_expected_t / discount_factor

    fair_value_0 = nav0 + pv_milestone
    bull_target = nav0 + mrv_t
    downside_floor = max(nav0 - dilution_cost_t, 0.0)
    upside_vs_price = ((fair_value_0 - current_price) / current_price) if current_price > 0 else 0.0

    return {
        "nav0": nav0,
        "p_fail": p_fail,
        "dilution_cost_t": dilution_cost_t,
        "expected_upside_t": expected_upside_t,
        "expected_dilution_t": expected_dilution_t,
        "net_expected_t": net_expected_t,
        "discount_factor": discount_factor,
        "pv_milestone": pv_milestone,
        "fair_value_0": fair_value_0,
        "bull_target": bull_target,
        "downside_floor": downside_floor,
        "upside_vs_price": upside_vs_price,
    }


def default_watchlist_df():
    return pd.DataFrame(
        [
            {
                "Ticker": "BYAH",
                "Company / Catalyst": "Park Ha (Contract Rollout)",
                "Current Price ($)": 2.36,
                "NAV_0 ($)": 2.38,
                "Success Odds (%)": 50.0,
                "MRV_t ($)": 2.61,
                "Dilution Haircut (%)": 70,
                "Time (Yrs)": 1.0,
                "Discount Rate (%)": 15.0,
            },
            {
                "Ticker": "RKLB",
                "Company / Catalyst": "Rocket Lab (Neutron Launch)",
                "Current Price ($)": 24.50,
                "NAV_0 ($)": 1.15,
                "Success Odds (%)": 75.0,
                "MRV_t ($)": 34.00,
                "Dilution Haircut (%)": 20,
                "Time (Yrs)": 1.0,
                "Discount Rate (%)": 14.0,
            },
            {
                "Ticker": "RXRX",
                "Company / Catalyst": "Recursion (Phase 2 Readout)",
                "Current Price ($)": 7.20,
                "NAV_0 ($)": 1.85,
                "Success Odds (%)": 35.0,
                "MRV_t ($)": 16.50,
                "Dilution Haircut (%)": 50,
                "Time (Yrs)": 0.75,
                "Discount Rate (%)": 15.0,
            },
        ]
    )


# ---------------------------------------------------------
# Initialize Session State
# ---------------------------------------------------------
defaults = {
    "ticker_input": "BYAH",
    "company_label": "Park Ha Biological Technology Co., Ltd.",
    "current_price": 2.36,
    "cash_input": 5_657_495.0,
    "debt_input": 186_331.0,
    "shares_input": 2_298_000.0,
    "p_success_pct": 50,
    "mrv_t": 2.61,
    "d_pct": 70,
    "t_years": 1.0,
    "r_pct": 15.0,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

if "watchlist_df" not in st.session_state:
    st.session_state["watchlist_df"] = default_watchlist_df()

# ---------------------------------------------------------
# Header
# ---------------------------------------------------------
st.title("📈 Milestone Re-Valuation Stock Model")
st.caption(
    "A real-options valuation framework for clinical-stage biotechs, startups, and contract-driven growth stocks."
)

st.latex(
    r"	ext{Fair Value}_0 = 	ext{NAV}_0 + rac{(P_{	ext{success}, t} 	imes 	ext{MRV}_t) - ((1 - P_{	ext{success}, t}) 	imes (	ext{NAV}_0 	imes D\%))}{(1 + r)^t}"
)

# ---------------------------------------------------------
# Sidebar: Live Ticker Lookup & Single-Stock Inputs
# ---------------------------------------------------------
with st.sidebar:
    st.header("1. Live Yahoo Finance Fetch")
    fetch_col1, fetch_col2 = st.columns([2, 1])
    with fetch_col1:
        ticker_query = st.text_input(
            "Ticker Symbol",
            value=st.session_state["ticker_input"],
            label_visibility="collapsed",
            placeholder="e.g., BYAH, RKLB, RXRX",
        )
    with fetch_col2:
        fetch_clicked = st.button("Fetch", use_container_width=True, type="primary")

    if fetch_clicked:
        with st.spinner(f"Fetching {ticker_query.upper()}..."):
            data, err = fetch_ticker_fundamentals(ticker_query)
        if err:
            st.error(err)
        else:
            st.session_state["ticker_input"] = data["ticker"]
            st.session_state["company_label"] = data["name"]
            st.session_state["current_price"] = data["price"]
            st.session_state["cash_input"] = data["cash"]
            st.session_state["debt_input"] = data["debt"]
            st.session_state["shares_input"] = data["shares"]
            st.success(f"Loaded {data['ticker']} (${data['price']:.2f})")

    st.divider()
    st.header("2. Balance Sheet Floor (NAV₀)")
    current_price = st.number_input(
        "Current Market Price P₀ ($)",
        min_value=0.01,
        value=float(st.session_state["current_price"]),
        step=0.05,
        format="%.2f",
    )
    cash = st.number_input(
        "Cash & Short-Term Investments ($)",
        min_value=0.0,
        value=float(st.session_state["cash_input"]),
        step=100_000.0,
        format="%.0f",
    )
    debt = st.number_input(
        "Total Debt ($)",
        min_value=0.0,
        value=float(st.session_state["debt_input"]),
        step=50_000.0,
        format="%.0f",
    )
    shares = st.number_input(
        "Fully Diluted Shares",
        min_value=1.0,
        value=float(st.session_state["shares_input"]),
        step=50_000.0,
        format="%.0f",
    )

    nav0 = max((cash - debt) / shares, 0.0)
    st.info(f"**Calculated NAV₀:** ${nav0:,.2f} / share")

    st.divider()
    st.header("3. Milestone & Dilution Inputs")
    p_success_pct = st.slider(
        "Milestone Success Odds (P_success,t)",
        min_value=5,
        max_value=95,
        value=int(st.session_state["p_success_pct"]),
        step=5,
        format="%d%%",
    )
    mrv_t = st.number_input(
        "Milestone Re-Valuation Upside MRV_t ($/sh)",
        min_value=0.0,
        value=float(st.session_state["mrv_t"]),
        step=0.25,
        format="%.2f",
        help="Incremental per-share value added ABOVE NAV_0 if the milestone succeeds.",
    )
    d_pct = st.select_slider(
        "Failure Dilution Haircut (D% in 10% steps)",
        options=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        value=int(st.session_state["d_pct"]),
        format_func=lambda x: f"{x}%",
    )
    t_years = st.slider(
        "Time to Milestone t (Years)",
        min_value=0.25,
        max_value=5.0,
        value=float(st.session_state["t_years"]),
        step=0.25,
    )
    r_pct = st.slider(
        "Annual Discount Rate r (%)",
        min_value=5.0,
        max_value=30.0,
        value=float(st.session_state["r_pct"]),
        step=0.5,
        format="%.1f%%",
    )

# ---------------------------------------------------------
# Main Navigation Tabs
# ---------------------------------------------------------
tab_single, tab_watchlist, tab_rubric = st.tabs(
    [
        "🎯 Single-Stock Analyzer",
        "📊 Multi-Stock Comparison Watchlist",
        "📘 Dilution Rubric & Formula Guide",
    ]
)

# =========================================================
# TAB 1: Single-Stock Analyzer
# =========================================================
with tab_single:
    res = compute_valuation(
        nav0=nav0,
        p_success=p_success_pct / 100.0,
        mrv_t=mrv_t,
        d_pct=d_pct / 100.0,
        r_rate=r_pct / 100.0,
        t_years=t_years,
        current_price=current_price,
    )

    st.subheader(f"{st.session_state['ticker_input'].upper()} — {st.session_state['company_label']}")

    # Three-Scenario Output Cards
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        label="🚀 Bull Target (If Milestone Hits)",
        value=f"${res['bull_target']:,.2f}",
        delta=f"{((res['bull_target'] - current_price) / current_price):+.1%} vs P₀",
    )
    c2.metric(
        label="⚖️ Risk-Adjusted Fair Value₀",
        value=f"${res['fair_value_0']:,.2f}",
        delta=f"{res['upside_vs_price']:+.1%} vs P₀",
    )
    c3.metric(
        label="🛡️ Downside Floor (If Misses)",
        value=f"${res['downside_floor']:,.2f}",
        delta=f"{((res['downside_floor'] - current_price) / current_price):+.1%} vs P₀",
    )
    c4.metric(
        label="💵 Baseline Cash Floor (NAV₀)",
        value=f"${nav0:,.2f}",
        delta=f"{(nav0 / current_price):.1%} of P₀",
        delta_color="off",
    )

    # Valuation Signal Banner
    if res["fair_value_0"] > current_price * 1.05:
        st.success(
            f"**UNDERVALUED SIGNAL:** Fair Value₀ (**${res['fair_value_0']:,.2f}**) is **{res['upside_vs_price']:+.1%}** above current market price (**${current_price:,.2f}**)."
        )
    elif res["fair_value_0"] < current_price * 0.95:
        st.error(
            f"**OVERVALUED SIGNAL:** Fair Value₀ (**${res['fair_value_0']:,.2f}**) is **{res['upside_vs_price']:+.1%}** below current market price (**${current_price:,.2f}**)."
        )
    else:
        st.warning(
            f"**FAIRLY PRICED:** Fair Value₀ (**${res['fair_value_0']:,.2f}**) trades within ±5% of current market price (**${current_price:,.2f}**)."
        )

    # Heavy-Lifting Split Bar
    if res["fair_value_0"] > 0:
        nav_share = min(max(nav0 / res["fair_value_0"], 0.0), 1.0)
        milestone_share = 1.0 - nav_share
        st.markdown(
            f"**Where the Valuation Heavy Lifting Lives:** `{nav_share:.1%}` Balance Sheet Floor (`NAV₀`) vs. `{milestone_share:.1%}` Discounted Milestone Value"
        )
        st.progress(nav_share)

    st.divider()

    col_left, col_right = st.columns([1, 1.3])
    with col_left:
        st.markdown("#### Step-by-Step Formula Breakdown")
        breakdown_df = pd.DataFrame(
            {
                "Component": [
                    "1. Baseline Cash Floor (NAV₀)",
                    "2. Bull Case Expected Upside (P_success × MRV_t)",
                    "3. Failure Dilution Cost (NAV₀ × D%)",
                    "4. Bear Case Expected Drag ((1 - P) × Dilution Cost)",
                    "5. Net Expected Outcome at Time t",
                    "6. Discount Factor (1 + r)^t",
                    "7. Present Value of Milestone",
                    "8. Final Risk-Adjusted Fair Value₀",
                ],
                "Value ($/sh)": [
                    f"${nav0:,.2f}",
                    f"+${res['expected_upside_t']:,.2f}",
                    f"${res['dilution_cost_t']:,.2f}",
                    f"-${res['expected_dilution_t']:,.2f}",
                    f"${res['net_expected_t']:,.2f}",
                    f"{res['discount_factor']:.3f}x",
                    f"${res['pv_milestone']:,.2f}",
                    f"${res['fair_value_0']:,.2f}",
                ],
            }
        )
        st.dataframe(breakdown_df, hide_index=True, use_container_width=True)

    with col_right:
        st.markdown("#### Sensitivity Matrix: Fair Value₀ ($/sh)")
        st.caption("Rows = Milestone Success Odds (`P_success,t`) | Columns = Failure Dilution Haircut (`D%`)")

        prob_grid = [0.20, 0.35, 0.50, 0.65, 0.80]
        dil_grid = [0.10, 0.30, 0.50, 0.70, 0.90]
        matrix_data = {}
        for d_val in dil_grid:
            col_vals = []
            for p_val in prob_grid:
                fv = nav0 + (
                    (p_val * mrv_t) - ((1.0 - p_val) * (nav0 * d_val))
                ) / ((1.0 + (r_pct / 100.0)) ** t_years)
                col_vals.append(round(fv, 2))
            matrix_data[f"D% = {int(d_val * 100)}%"] = col_vals

        sens_df = pd.DataFrame(
            matrix_data,
            index=[f"P_success = {int(p * 100)}%" for p in prob_grid],
        )
        st.dataframe(sens_df.style.format("${:,.2f}"), use_container_width=True)

# =========================================================
# TAB 2: Multi-Stock Comparison Watchlist (with CSV Export/Import)
# =========================================================
with tab_watchlist:
    st.subheader("Multi-Stock Comparison Watchlist")
    st.markdown(
        "Compare multiple biotechs, startups, or contract-growth stocks side-by-side. Edit cells directly, fetch live prices, or import/export watchlists via CSV."
    )

    # Action Toolbar: Live Price Refresh, Reset, and CSV Import/Export
    btn_col1, btn_col2, btn_col3 = st.columns([1.2, 1.2, 1.6])
    with btn_col1:
        refresh_prices = st.button("🔄 Refresh Live Prices (Yahoo Finance)", use_container_width=True)
    with btn_col2:
        reset_watchlist = st.button("↩️ Reset Default Watchlist", use_container_width=True)
    with btn_col3:
        csv_export = st.session_state["watchlist_df"].to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Export Watchlist to CSV",
            data=csv_export,
            file_name="milestone_revaluation_watchlist.csv",
            mime="text/csv",
            use_container_width=True,
        )

    # CSV Uploader Expander
    with st.expander("📤 Import Custom Watchlist CSV"):
        uploaded_csv = st.file_uploader(
            "Upload a CSV previously exported from this app (or matching the column headers below):",
            type=["csv"],
        )
        if uploaded_csv is not None:
            try:
                imported_df = pd.read_csv(uploaded_csv)
                required_cols = [
                    "Ticker",
                    "Company / Catalyst",
                    "Current Price ($)",
                    "NAV_0 ($)",
                    "Success Odds (%)",
                    "MRV_t ($)",
                    "Dilution Haircut (%)",
                    "Time (Yrs)",
                    "Discount Rate (%)",
                ]
                missing_cols = [c for c in required_cols if c not in imported_df.columns]
                if missing_cols:
                    st.error(f"CSV is missing required columns: {', '.join(missing_cols)}")
                else:
                    if st.button("✅ Load Uploaded CSV into Watchlist", type="primary"):
                        st.session_state["watchlist_df"] = imported_df[required_cols].copy()
                        st.success("Watchlist updated from CSV!")
                        st.rerun()
            except Exception as e:
                st.error(f"Could not read CSV file: {e}")

    if reset_watchlist:
        st.session_state["watchlist_df"] = default_watchlist_df()
        st.rerun()

    if refresh_prices:
        df_copy = st.session_state["watchlist_df"].copy()
        updated_count = 0
        with st.spinner("Updating live stock prices from Yahoo Finance..."):
            for idx, row in df_copy.iterrows():
                sym = str(row["Ticker"]).strip().upper()
                if sym:
                    fetched, err = fetch_ticker_fundamentals(sym)
                    if fetched and not err:
                        df_copy.at[idx, "Current Price ($)"] = fetched["price"]
                        updated_count += 1
        st.session_state["watchlist_df"] = df_copy
        st.success(f"Updated live prices for {updated_count} ticker(s).")

    # Editable Input Grid
    edited_df = st.data_editor(
        st.session_state["watchlist_df"],
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Ticker": st.column_config.TextColumn("Ticker", required=True),
            "Company / Catalyst": st.column_config.TextColumn("Company / Catalyst"),
            "Current Price ($)": st.column_config.NumberColumn("Price P₀ ($)", min_value=0.01, format="$%.2f"),
            "NAV_0 ($)": st.column_config.NumberColumn("NAV₀ ($)", min_value=0.0, format="$%.2f"),
            "Success Odds (%)": st.column_config.NumberColumn("P_success (%)", min_value=0.0, max_value=100.0, format="%.0f%%"),
            "MRV_t ($)": st.column_config.NumberColumn("MRV_t ($)", min_value=0.0, format="$%.2f"),
            "Dilution Haircut (%)": st.column_config.SelectboxColumn(
                "D% Haircut",
                options=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
                required=True,
            ),
            "Time (Yrs)": st.column_config.NumberColumn("Time t (Yrs)", min_value=0.1, max_value=10.0, step=0.25, format="%.2f"),
            "Discount Rate (%)": st.column_config.NumberColumn("Rate r (%)", min_value=1.0, max_value=50.0, step=0.5, format="%.1f%%"),
        },
        key="watchlist_editor",
    )
    st.session_state["watchlist_df"] = edited_df

    # Compute Ranked Results
    if not edited_df.empty:
        results_rows = []
        for _, row in edited_df.iterrows():
            sym = str(row.get("Ticker", "")).strip().upper()
            if not sym:
                continue
            p0 = float(row.get("Current Price ($)", 0.0) or 0.0)
            n0 = float(row.get("NAV_0 ($)", 0.0) or 0.0)
            ps = float(row.get("Success Odds (%)", 50.0) or 0.0) / 100.0
            mrv = float(row.get("MRV_t ($)", 0.0) or 0.0)
            d_h = float(row.get("Dilution Haircut (%)", 50.0) or 0.0) / 100.0
            ty = float(row.get("Time (Yrs)", 1.0) or 1.0)
            rr = float(row.get("Discount Rate (%)", 15.0) or 15.0) / 100.0

            calc = compute_valuation(n0, ps, mrv, d_h, rr, ty, p0)
            signal = (
                "🟢 Undervalued"
                if calc["fair_value_0"] > p0 * 1.05
                else ("🔴 Overvalued" if calc["fair_value_0"] < p0 * 0.95 else "🟡 Fairly Priced")
            )
            results_rows.append(
                {
                    "Ticker": sym,
                    "Company / Catalyst": row.get("Company / Catalyst", ""),
                    "NAV₀ Floor": round(n0, 2),
                    "Current Price P₀": round(p0, 2),
                    "Downside Floor": round(calc["downside_floor"], 2),
                    "Fair Value₀": round(calc["fair_value_0"], 2),
                    "Bull Target": round(calc["bull_target"], 2),
                    "Implied Upside (%)": round(calc["upside_vs_price"] * 100.0, 1),
                    "Signal": signal,
                }
            )

        if results_rows:
            ranked_df = pd.DataFrame(results_rows).sort_values(
                by="Implied Upside (%)", ascending=False
            )

            st.markdown("#### Ranked Valuation Comparison")
            st.dataframe(
                ranked_df.style.format(
                    {
                        "NAV₀ Floor": "${:,.2f}",
                        "Current Price P₀": "${:,.2f}",
                        "Downside Floor": "${:,.2f}",
                        "Fair Value₀": "${:,.2f}",
                        "Bull Target": "${:,.2f}",
                        "Implied Upside (%)": "{:+.1f}%",
                    }
                ),
                hide_index=True,
                use_container_width=True,
            )

            st.markdown("#### Visual Comparison: NAV₀ Floor vs. Market Price P₀ vs. Fair Value₀")
            chart_df = ranked_df.set_index("Ticker")[
                ["NAV₀ Floor", "Current Price P₀", "Fair Value₀"]
            ]
            st.bar_chart(chart_df, barmode="group")

# =========================================================
# TAB 3: Dilution Rubric & Formula Guide
# =========================================================
with tab_rubric:
    st.subheader("10% Step Dilution Haircut Rubric (`D%`)")
    st.markdown(
        "Select your 10% step haircut based on **cash runway** and **management's historical financing behavior** in the latest 10-K/10-Q:"
    )
    rubric_df = pd.DataFrame(
        [
            {
                "D% Tier": "10% – 20%",
                "Company Profile": "Fortress Balance Sheet / SpaceX-Style Leader",
                "Runway & Financing History": "3+ years of cash runway or profitable operations; high valuation multiple means raising capital causes minimal equity dilution.",
            },
            {
                "D% Tier": "30% – 40%",
                "Company Profile": "Healthy Clinical Biotech / Growth Co.",
                "Runway & Financing History": "1.5–2.5 years of cash remaining; history of clean institutional offerings without toxic warrant coverage.",
            },
            {
                "D% Tier": "50% – 60%",
                "Company Profile": "Average Pre-Readout Biotech",
                "Runway & Financing History": "~1–1.5 years of cash; will need to raise money within 6–12 months of a trial miss at a 25%–35% discount.",
            },
            {
                "D% Tier": "70% – 80%",
                "Company Profile": "Tight Runway / Serial Diluter",
                "Runway & Financing History": "Under 12 months of cash or repeated history of discounted registered direct / PIPE offerings with heavy warrants.",
            },
            {
                "D% Tier": "90% – 100%",
                "Company Profile": "Single-Asset / Existential Risk",
                "Runway & Financing History": "One-drug company with <6 months of cash; milestone failure risks restructuring, reverse splits, or near-total equity wipeout.",
            },
        ]
    )
    st.dataframe(rubric_df, hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("Quick Variable Reference")
    st.markdown(
        """
        * **`NAV₀` (Net Cash / Asset Floor Today):** `(Cash & Short-Term Investments − Total Debt) ÷ Fully Diluted Shares`. Anchors the model to tangible balance-sheet value right now (`t = 0`).
        * **`P_success,t` (Milestone Success Odds):** Probability (`0%` to `100%`) that the upcoming clinical readout or commercial contract succeeds.
        * **`MRV_t` (Milestone Re-Valuation):** Incremental per-share value **above `NAV₀`** unlocked when the milestone succeeds.
        * **`D%` (Failure Dilution Haircut):** 10% step percentage (`10%`–`100%`) of `NAV₀` destroyed if the milestone fails (`1 − P_success,t`) and management must issue discounted rescue shares.
        * **`r` & `t` (Discount Rate & Time):** Discounts the future expected outcome at milestone time `t` (in years) back to today (`t = 0`).
        """
    )
