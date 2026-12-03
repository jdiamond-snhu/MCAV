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

st.markdown("""
<style>
    .metric-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 10px;
    }
    .metric-label {
        font-size: 0.82rem;
        font-weight: 600;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .metric-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0f172a;
        margin: 4px 0;
    }
    .metric-sub {
        font-size: 0.82rem;
        color: #475569;
    }
    .formula-box {
        background-color: #f1f5f9;
        border-left: 4px solid #2563eb;
        border-radius: 8px;
        padding: 14px 18px;
        margin-bottom: 16px;
    }
</style>
""", unsafe_allow_html=True)

DEFAULTS = {
    "ticker": "",
    "company_name": "",
    "current_price": 0.0,
    "cash": 0.0,
    "debt": 0.0,
    "shares": 1.0,
    "milestone_desc": "",
    "p_success": 50,
    "mrv": 0.0,
    "dilution_pct": 50,
    "discount_rate": 15.0,
    "time_years": 1.0,
}

for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


def reset_all_sections():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state["fetch_status"] = ("info", "All sections reset to clean defaults.")


def fetch_yahoo_data(symbol: str):
    if not HAS_YF:
        return None, "yfinance is not installed. Check requirements.txt."
    clean_sym = symbol.strip().upper()
    if not clean_sym:
        return None, "Enter a ticker symbol first."
    try:
        tk = yf.Ticker(clean_sym)
        info = tk.info or {}
        price = (
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or info.get("previousClose")
            or 0.0
        )
        name = info.get("shortName") or info.get("longName") or clean_sym
        total_cash = info.get("totalCash") or 0.0
        total_debt = info.get("totalDebt") or 0.0
        shares = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding") or 0.0

        bs = tk.quarterly_balance_sheet
        if bs is not None and not bs.empty:
            latest = bs.iloc[:, 0]
            if total_cash == 0.0:
                for key in ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]:
                    if key in latest.index and pd.notna(latest[key]):
                        total_cash = float(latest[key])
                        break
            if total_debt == 0.0:
                for key in ["Total Debt", "Long Term Debt And Capital Lease Obligation"]:
                    if key in latest.index and pd.notna(latest[key]):
                        total_debt = float(latest[key])
                        break
            if shares == 0.0:
                for key in ["Ordinary Shares Number", "Share Issued"]:
                    if key in latest.index and pd.notna(latest[key]):
                        shares = float(latest[key])
                        break

        if price == 0.0 and total_cash == 0.0 and shares == 0.0:
            return None, f"No financial data returned for '{clean_sym}'. Check the ticker or enter values manually."

        return {
            "ticker": clean_sym,
            "company_name": name,
            "current_price": round(float(price), 2),
            "cash": round(float(total_cash) / 1e6, 2),
            "debt": round(float(total_debt) / 1e6, 2),
            "shares": round(float(shares) / 1e6, 3) if shares > 0 else 1.0,
        }, f"Loaded {name} ({clean_sym}) from Yahoo Finance."
    except Exception as exc:
        return None, f"Lookup error for '{clean_sym}': {exc}"


# --- SIDEBAR ---
with st.sidebar:
    st.title("⚙️ Valuation Inputs")
    if st.button("🔄 Reset All Sections", use_container_width=True):
        reset_all_sections()
        st.rerun()

    st.divider()
    st.subheader("1. Balance Sheet & Floor (NAV₀)")

    col_tk, col_btn = st.columns([2.2, 1])
    with col_tk:
        ticker_input = st.text_input(
            "Ticker Symbol",
            key="ticker",
            placeholder="e.g., RKLB, MRNA",
        )
    with col_btn:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        fetch_clicked = st.button("Fetch", use_container_width=True)

    if fetch_clicked:
        data, msg = fetch_yahoo_data(ticker_input)
        if data:
            st.session_state["company_name"] = data["company_name"]
            st.session_state["current_price"] = data["current_price"]
            st.session_state["cash"] = data["cash"]
            st.session_state["debt"] = data["debt"]
            st.session_state["shares"] = data["shares"]
            st.session_state["fetch_status"] = ("success", msg)
            st.rerun()
        else:
            st.session_state["fetch_status"] = ("warning", msg)

    if "fetch_status" in st.session_state:
        level, text = st.session_state["fetch_status"]
        if level == "success":
            st.success(text)
        elif level == "warning":
            st.warning(text)
        else:
            st.info(text)

    st.text_input("Company Name (Optional)", key="company_name", placeholder="Company name")
    current_price = st.number_input("Current Market Price P₀ ($)", min_value=0.0, step=0.10, format="%.2f", key="current_price")
    cash_m = st.number_input("Cash & Short-Term Inv. ($M)", min_value=0.0, step=0.50, format="%.2f", key="cash")
    debt_m = st.number_input("Total Debt ($M)", min_value=0.0, step=0.50, format="%.2f", key="debt")
    shares_m = st.number_input("Diluted Shares Outstanding (M)", min_value=0.001, step=0.10, format="%.3f", key="shares")

    st.divider()
    st.subheader("2. Milestone Catalyst (MRVₜ)")
    st.text_input("Next Significant Milestone", key="milestone_desc", placeholder="e.g., Phase 3 readout, Major contract")
    p_success_pct = st.slider("Milestone Success Odds (P_success,t %)", min_value=5, max_value=95, step=5, key="p_success")
    mrv_t = st.number_input("Milestone Re-Valuation Upside MRVₜ ($/sh)", min_value=0.0, step=0.25, format="%.2f", key="mrv")

    st.divider()
    st.subheader("3. Downside Dilution & Time")
    dilution_pct = st.select_slider(
        "Failure Dilution Haircut (D% of NAV₀)",
        options=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        key="dilution_pct",
    )
    discount_rate_pct = st.number_input("Annual Discount Rate r (%)", min_value=0.0, max_value=50.0, step=0.5, format="%.1f", key="discount_rate")
    time_years = st.number_input("Time to Milestone t (Years)", min_value=0.05, max_value=10.0, step=0.25, format="%.2f", key="time_years")


# --- CORE MATH ---
net_cash_m = cash_m - debt_m
nav_0 = net_cash_m / shares_m if shares_m > 0 else 0.0
p_succ = p_success_pct / 100.0
p_fail = 1.0 - p_succ
d_frac = dilution_pct / 100.0
r = discount_rate_pct / 100.0
t = time_years

dilution_cost_t = nav_0 * d_frac
expected_bull_t = p_succ * mrv_t
expected_bear_t = p_fail * dilution_cost_t
net_expected_t = expected_bull_t - expected_bear_t
discount_factor = (1.0 + r) ** t
pv_catalyst = net_expected_t / discount_factor if discount_factor > 0 else net_expected_t

fair_value_0 = nav_0 + pv_catalyst
bull_target = nav_0 + mrv_t
downside_floor = nav_0 - dilution_cost_t


# --- MAIN HEADER & FORMULA ---
display_title = st.session_state["company_name"].strip() or st.session_state["ticker"].strip().upper() or "Single-Stock Valuation"
st.title(f"📈 MCAV — {display_title}")
st.caption("Milestone Catalyst & Asset Valuation Model for Pre-Profit Biotechs & Contract-Driven Growth Stocks")

st.markdown('<div class="formula-box">', unsafe_allow_html=True)
st.markdown("**Predictive Fair Value Formula:**")
st.latex(
    r"\text{Fair Value}_0 = \text{NAV}_0 + \frac{(P_{\text{success}, t} \times \text{MRV}_t) - \left((1 - P_{\text{success}, t}) \times (\text{NAV}_0 \times D\%)\right)}{(1 + r)^t}"
)
st.markdown(
    "**Where:** `NAV₀` = Net Cash Floor Today ($/sh) · `P_success,t` = Success Odds · "
    "`MRVₜ` = Incremental Milestone Re-Valuation ($/sh) · `D%` = Failure Dilution Haircut · "
    "`r` = Discount Rate · `t` = Years to Milestone"
)
st.markdown("</div>", unsafe_allow_html=True)

tab_single, tab_watch = st.tabs(["📊 Single-Stock Valuation", "📋 Multi-Stock Watchlist & Comparison"])

with tab_single:
    # Signal Banner
    if current_price > 0:
        diff_pct = ((fair_value_0 - current_price) / current_price) * 100.0
        if fair_value_0 > current_price * 1.05:
            st.success(f"**Undervalued Signal:** Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is **{diff_pct:+.1f}%** above Current Market Price (**${current_price:,.2f}**).")
        elif fair_value_0 < current_price * 0.95:
            st.error(f"**Overvalued / Priced-for-Perfection Signal:** Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is **{diff_pct:+.1f}%** below Current Market Price (**${current_price:,.2f}**).")
        else:
            st.info(f"**Fairly Valued Signal:** Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is within ±5% of Current Market Price (**${current_price:,.2f}**).")
    else:
        st.info("Enter balance sheet and milestone inputs in the sidebar (or fetch a ticker) to evaluate against a live market price.")

    # 4 Scenario Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">1. Net Cash Floor (NAV₀)</div>
            <div class="metric-value">${nav_0:,.2f}</div>
            <div class="metric-sub">Net Cash: ${net_cash_m:,.2f}M</div>
        </div>
""", unsafe_allow_html=True)

DEFAULTS = {
    "ticker": "",
    "company_name": "",
    "current_price": 0.0,
    "cash": 0.0,
    "debt": 0.0,
    "shares": 1.0,
    "milestone_desc": "",
    "p_success": 50,
    "mrv": 0.0,
    "dilution_pct": 50,
    "discount_rate": 15.0,
    "time_years": 1.0,
}

for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


def reset_all_sections():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state["fetch_status"] = ("info", "All sections reset to clean defaults.")


def fetch_yahoo_data(symbol: str):
    if not HAS_YF:
        return None, "yfinance is not installed. Check requirements.txt."
    clean_sym = symbol.strip().upper()
    if not clean_sym:
        return None, "Enter a ticker symbol first."
    try:
        tk = yf.Ticker(clean_sym)
        info = tk.info or {}
        price = (
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or info.get("previousClose")
            or 0.0
        )
        name = info.get("shortName") or info.get("longName") or clean_sym
        total_cash = info.get("totalCash") or 0.0
        total_debt = info.get("totalDebt") or 0.0
        shares = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding") or 0.0

        bs = tk.quarterly_balance_sheet
        if bs is not None and not bs.empty:
            latest = bs.iloc[:, 0]
            if total_cash == 0.0:
                for key in ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]:
                    if key in latest.index and pd.notna(latest[key]):
                        total_cash = float(latest[key])
                        break
            if total_debt == 0.0:
                for key in ["Total Debt", "Long Term Debt And Capital Lease Obligation"]:
                    if key in latest.index and pd.notna(latest[key]):
                        total_debt = float(latest[key])
                        break
            if shares == 0.0:
                for key in ["Ordinary Shares Number", "Share Issued"]:
                    if key in latest.index and pd.notna(latest[key]):
                        shares = float(latest[key])
                        break

        if price == 0.0 and total_cash == 0.0 and shares == 0.0:
            return None, f"No financial data returned for '{clean_sym}'. Check the ticker or enter values manually."

        return {
            "ticker": clean_sym,
            "company_name": name,
            "current_price": round(float(price), 2),
            "cash": round(float(total_cash) / 1e6, 2),
            "debt": round(float(total_debt) / 1e6, 2),
            "shares": round(float(shares) / 1e6, 3) if shares > 0 else 1.0,
        }, f"Loaded {name} ({clean_sym}) from Yahoo Finance."
    except Exception as exc:
        return None, f"Lookup error for '{clean_sym}': {exc}"


# --- SIDEBAR ---
with st.sidebar:
    st.title("⚙️ Valuation Inputs")
    if st.button("🔄 Reset All Sections", use_container_width=True):
        reset_all_sections()
        st.rerun()

    st.divider()
    st.subheader("1. Balance Sheet & Floor (NAV₀)")

    col_tk, col_btn = st.columns([2.2, 1])
    with col_tk:
        ticker_input = st.text_input(
            "Ticker Symbol",
            key="ticker",
            placeholder="e.g., RKLB, MRNA",
        )
    with col_btn:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        fetch_clicked = st.button("Fetch", use_container_width=True)

    if fetch_clicked:
        data, msg = fetch_yahoo_data(ticker_input)
        if data:
            st.session_state["company_name"] = data["company_name"]
            st.session_state["current_price"] = data["current_price"]
            st.session_state["cash"] = data["cash"]
            st.session_state["debt"] = data["debt"]
            st.session_state["shares"] = data["shares"]
            st.session_state["fetch_status"] = ("success", msg)
            st.rerun()
        else:
            st.session_state["fetch_status"] = ("warning", msg)

    if "fetch_status" in st.session_state:
        level, text = st.session_state["fetch_status"]
        if level == "success":
            st.success(text)
        elif level == "warning":
            st.warning(text)
        else:
            st.info(text)

    st.text_input("Company Name (Optional)", key="company_name", placeholder="Company name")
    current_price = st.number_input("Current Market Price P₀ ($)", min_value=0.0, step=0.10, format="%.2f", key="current_price")
    cash_m = st.number_input("Cash & Short-Term Inv. ($M)", min_value=0.0, step=0.50, format="%.2f", key="cash")
    debt_m = st.number_input("Total Debt ($M)", min_value=0.0, step=0.50, format="%.2f", key="debt")
    shares_m = st.number_input("Diluted Shares Outstanding (M)", min_value=0.001, step=0.10, format="%.3f", key="shares")

    st.divider()
    st.subheader("2. Milestone Catalyst (MRVₜ)")
    st.text_input("Next Significant Milestone", key="milestone_desc", placeholder="e.g., Phase 3 readout, Major contract")
    p_success_pct = st.slider("Milestone Success Odds (P_success,t %)", min_value=5, max_value=95, step=5, key="p_success")
    mrv_t = st.number_input("Milestone Re-Valuation Upside MRVₜ ($/sh)", min_value=0.0, step=0.25, format="%.2f", key="mrv")

    st.divider()
    st.subheader("3. Downside Dilution & Time")
    dilution_pct = st.select_slider(
        "Failure Dilution Haircut (D% of NAV₀)",
        options=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        key="dilution_pct",
    )
    discount_rate_pct = st.number_input("Annual Discount Rate r (%)", min_value=0.0, max_value=50.0, step=0.5, format="%.1f", key="discount_rate")
    time_years = st.number_input("Time to Milestone t (Years)", min_value=0.05, max_value=10.0, step=0.25, format="%.2f", key="time_years")


# --- CORE MATH ---
net_cash_m = cash_m - debt_m
nav_0 = net_cash_m / shares_m if shares_m > 0 else 0.0
p_succ = p_success_pct / 100.0
p_fail = 1.0 - p_succ
d_frac = dilution_pct / 100.0
r = discount_rate_pct / 100.0
t = time_years

dilution_cost_t = nav_0 * d_frac
expected_bull_t = p_succ * mrv_t
expected_bear_t = p_fail * dilution_cost_t
net_expected_t = expected_bull_t - expected_bear_t
discount_factor = (1.0 + r) ** t
pv_catalyst = net_expected_t / discount_factor if discount_factor > 0 else net_expected_t

fair_value_0 = nav_0 + pv_catalyst
bull_target = nav_0 + mrv_t
downside_floor = nav_0 - dilution_cost_t


# --- MAIN HEADER & FORMULA ---
display_title = st.session_state["company_name"].strip() or st.session_state["ticker"].strip().upper() or "Single-Stock Valuation"
st.title(f"📈 MCAV — {display_title}")
st.caption("Milestone Catalyst & Asset Valuation Model for Pre-Profit Biotechs & Contract-Driven Growth Stocks")

st.markdown('<div class="formula-box">', unsafe_allow_html=True)
st.markdown("**Predictive Fair Value Formula:**")
st.latex(
    r"\text{Fair Value}_0 = \text{NAV}_0 + \frac{(P_{\text{success}, t} \times \text{MRV}_t) - \left((1 - P_{\text{success}, t}) \times (\text{NAV}_0 \times D\%)\right)}{(1 + r)^t}"
)
st.markdown(
    "**Where:** `NAV₀` = Net Cash Floor Today ($/sh) · `P_success,t` = Success Odds · "
    "`MRVₜ` = Incremental Milestone Re-Valuation ($/sh) · `D%` = Failure Dilution Haircut · "
    "`r` = Discount Rate · `t` = Years to Milestone"
)
st.markdown("</div>", unsafe_allow_html=True)

tab_single, tab_watch = st.tabs(["📊 Single-Stock Valuation", "📋 Multi-Stock Watchlist & Comparison"])

with tab_single:
    # Signal Banner
    if current_price > 0:
        diff_pct = ((fair_value_0 - current_price) / current_price) * 100.0
        if fair_value_0 > current_price * 1.05:
            st.success(f"**Undervalued Signal:** Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is **{diff_pct:+.1f}%** above Current Market Price (**${current_price:,.2f}**).")
        elif fair_value_0 < current_price * 0.95:
            st.error(f"**Overvalued / Priced-for-Perfection Signal:** Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is **{diff_pct:+.1f}%** below Current Market Price (**${current_price:,.2f}**).")
        else:
            st.info(f"**Fairly Valued Signal:** Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is within ±5% of Current Market Price (**${current_price:,.2f}**).")
    else:
        st.info("Enter balance sheet and milestone inputs in the sidebar (or fetch a ticker) to evaluate against a live market price.")

    # 4 Scenario Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">1. Net Cash Floor (NAV₀)</div>
            <div class="metric-value">${nav_0:,.2f}</div>
            <div class="metric-sub">Net Cash: ${net_cash_m:,.2f}M</div>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
        <div class="metric-card" style="border-color: #2563eb; background-color: #eff6ff;">
            <div class="metric-label" style="color: #1d4ed8;">2. Risk-Adjusted Fair Value₀</div>
            <div class="metric-value" style="color: #1e3a8a;">${fair_value_0:,.2f}</div>
            <div class="metric-sub">PV Catalyst: {pv_catalyst:+,.2f}/sh</div>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">3. Bull Target (If Hits)</div>
            <div class="metric-value" style="color: #15803d;">${bull_target:,.2f}</div>
            <div class="metric-sub">NAV₀ + MRVₜ (${mrv_t:,.2f})</div>
        </div>
        """, unsafe_allow_html=True)
    with c4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">4. Downside Floor (If Misses)</div>
            <div class="metric-value" style="color: #b91c1c;">${downside_floor:,.2f}</div>
