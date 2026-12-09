import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf

st.set_page_config(
    page_title="Milestone Re-Valuation Stock Calculator",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Milestone Contingent Asset Valuation (MCAV) Model")
st.write("A NAV anchored Framework for Calculating Pricing of Pre-Revenue Equities.")
st.write("**How to use:** Enter an asset ticker symbol and then choose either NAV via Balance Sheet for more user inputs, or NAV via current share price for the basic calculation.")
st.markdown(
    """
    Evaluate pre-revenue clinical biotechs, startups, and contract-driven growth stocks by anchoring 
    upside catalyst potential and downside dilution risk to **Net Cash / Asset Floor (`NAV₀`)**.
    """
)

st.latex(
    r"\text{Fair Value}_0 = \text{NAV}_0 + \frac{(P_{\text{success}, t} \times \text{MRV}_t) - ((1 - P_{\text{success}, t}) \times (\text{NAV}_0 \times D\%))}{(1 + r)^t}"
)

# --- TOP OF APP (Right below st.title) ---
st.caption(
    "📄 **White Paper:** [Milestone Contingent Asset Valuation (SSRN)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7794298) | "
    "💻 **Source Code:** [GitHub Repository](https://github.com/jdiamond-snhu/MCAV) | "
    "🏷️ **Version:** v1.0"
)

with st.expander("ℹ️ About the MCAV Model & Citation"):
    st.markdown("""
    **Overview:** This application implements the methodology detailed in the accompanying MCAV white paper. 
        
    **Suggested Citation:**
    ```bibtex
    @techreport{DiamondMCAV2026,
      author      = {Jeff Diamond},
      title       = {Milestone Contingent Asset Valuation (MCAV) Model: A NAV anchored Framework for Calculating Pricing of Pre-Revenue Equities.},
      institution = {SSRN Working Paper},
      year        = {2026},
      number      = {7794298}, 
      url         = {https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7794298}
    }
    ```
    """)

st.divider()

# Sidebar Inputs
with st.sidebar:
    st.header("1. Balance Sheet Inputs (10-K / 10-Q)")
    ticker = st.text_input("Ticker Symbol", value="BYAH").upper()
    market_price = st.number_input(
        "Current Market Price P₀ ($/share)", min_value=0.01, value=2.36, step=0.05, format="%.2f"
    )

    nav_mode = st.radio(
        "How would you like to enter NAV₀?",
        ["Calculate from Balance Sheet", "Enter NAV₀ Directly ($/share)"],
    )

    if nav_mode == "Calculate from Balance Sheet":
        cash = st.number_input("Cash & Short-Term Investments ($)", min_value=0.0, value=5657495.0, step=50000.0, format="%.0f")
        debt = st.number_input("Total Debt ($)", min_value=0.0, value=186331.0, step=10000.0, format="%.0f")
        shares = st.number_input("Diluted Share Count (incl. Pre-Funded Warrants)", min_value=1.0, value=2298000.0, step=10000.0, format="%.0f")
        nav_0 = (cash - debt) / shares
        st.info(f"**Calculated NAV₀:** ${nav_0:,.2f} / share")
    else:
        nav_0 = st.number_input("Baseline NAV₀ ($/share)", min_value=0.0, value=2.38, step=0.05, format="%.2f")

    st.header("2. Catalyst & Risk Assumptions")
    p_success_pct = st.slider("Milestone Success Odds (P_success,t)", min_value=5, max_value=95, value=50, step=5, format="%d%%")
    p_success = p_success_pct / 100.0

    mrv_t = st.number_input(
        "Milestone Re-Valuation Upside MRV_t ($/share above NAV₀)",
        min_value=0.0,
        value=2.61,
        step=0.25,
        format="%.2f",
        help="Incremental per-share value unlocked if the milestone succeeds.",
    )

    dilution_pct = st.select_slider(
        "Failure Dilution Haircut Tier (D%)",
        options=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        value=70,
        format_func=lambda x: f"{x}%",
        help="10% steps based on cash runway and historical financing dilution.",
    )
    d_rate = dilution_pct / 100.0

    discount_pct = st.slider("Annual Discount Rate (r)", min_value=5.0, max_value=30.0, value=15.0, step=0.5, format="%.1f%%")
    r = discount_pct / 100.0

    t_years = st.number_input(
        "Time to Milestone t (Years)",
        min_value=0.1,
        max_value=10.0,
        value=1.0,
        step=0.25,
        format="%.2f",
        help="0.5 = 6 months, 1.0 = 1 year",
    )

# Core Calculations
p_fail = 1.0 - p_success
dilution_cost = nav_0 * d_rate
expected_numerator = (p_success * mrv_t) - (p_fail * dilution_cost)
pv_catalyst = expected_numerator / ((1.0 + r) ** t_years)
fair_value_0 = nav_0 + pv_catalyst

bull_target = nav_0 + mrv_t
downside_floor = nav_0 - dilution_cost

vs_market_pct = ((fair_value_0 - market_price) / market_price) * 100 if market_price > 0 else 0.0
bull_vs_mkt = ((bull_target - market_price) / market_price) * 100 if market_price > 0 else 0.0
floor_vs_mkt = ((downside_floor - market_price) / market_price) * 100 if market_price > 0 else 0.0

# Top Three-Scenario Output Cards
st.subheader(f"Valuation Summary for {ticker}")
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Baseline Floor (NAV₀)",
        value=f"${nav_0:,.2f}",
        delta=f"{((nav_0 - market_price) / market_price) * 100:+.1f}% vs P₀",
    )

with col2:
    st.metric(
        label="1. Bull Target (If Milestone Hits)",
        value=f"${bull_target:,.2f}",
        delta=f"{bull_vs_mkt:+.1f}% vs P₀",
    )

with col3:
    st.metric(
        label="2. Risk-Adjusted Fair Value₀",
        value=f"${fair_value_0:,.2f}",
        delta=f"{vs_market_pct:+.1f}% vs P₀ (${market_price:,.2f})",
    )

with col4:
    st.metric(
        label="3. Downside Floor (If Miss + Dilution)",
        value=f"${downside_floor:,.2f}",
        delta=f"{floor_vs_mkt:+.1f}% vs P₀",
        delta_color="inverse",
    )

# Signal Banner & Heavy-Lifting Split
if fair_value_0 > market_price * 1.10:
    st.success(
        f"**Signal: UNDERVALUED** — Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is **{vs_market_pct:+.1f}%** above current market price (**${market_price:,.2f}**)."
    )
elif fair_value_0 < market_price * 0.90:
    st.error(
        f"**Signal: OVERVALUED (Priced for Perfection)** — Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) is **{vs_market_pct:+.1f}%** below current market price (**${market_price:,.2f}**)."
    )
else:
    st.warning(
        f"**Signal: FAIRLY VALUED** — Risk-Adjusted Fair Value₀ (**${fair_value_0:,.2f}**) trades within ±10% of current market price (**${market_price:,.2f}**)."
    )

if fair_value_0 > 0:
    nav_share = max(0.0, min(100.0, (nav_0 / fair_value_0) * 100))
    cat_share = max(0.0, 100.0 - nav_share)
    st.caption(
        f"**Value Composition ('Heavy-Lifting' Split):** {nav_share:.1f}% Cash Floor (NAV₀) | {cat_share:.1f}% Future Milestone Upside"
    )
    st.progress(int(round(nav_share)))

st.divider()

# Step-by-Step Math Breakdown & Sensitivity Matrix
left_col, right_col = st.columns([1, 1.3])

with left_col:
    st.subheader("Step-by-Step Formula Breakdown")
    breakdown_df = pd.DataFrame(
        {
            "Component": [
                "Baseline Asset Floor (NAV₀)",
                "Expected Upside (P_success × MRV_t)",
                "Expected Dilution Drag ((1 − P) × NAV₀ × D%)",
                "Net Expected Outcome at Time t",
                "Discounted Catalyst Value (PV)",
                "Risk-Adjusted Fair Value₀",
            ],
            "Value ($/sh)": [
                f"${nav_0:,.2f}",
                f"+${p_success * mrv_t:,.2f}",
                f"-${p_fail * dilution_cost:,.2f}",
                f"${expected_numerator:,.2f}",
                f"${pv_catalyst:,.2f}",
                f"${fair_value_0:,.2f}",
            ],
        }
    )
    st.table(breakdown_df)

    with st.expander("📋 10% Dilution Tier (D%) Guide"):
        st.markdown(
            """
            - **10%–20% (Fortress / High-Multiple):** 3+ yrs runway or market cap >5x NAV₀ with proven contracts.
            - **30%–40% (Healthy Clinical / Growth):** 1.5–2.5 yrs runway; clean institutional financings.
            - **50%–60% (Standard Pre-Readout):** 1–1.5 yrs runway; standard 25%–35% post-miss offering discount.
            - **70%–80% (Tight Runway / Serial Diluter):** <12 mos runway; history of PIPEs, warrants, or reverse splits.
            - **90%–100% (Single-Asset / Distressed):** <6 mos cash; binary event with existential dilution risk.
            """
        )

with right_col:
    st.subheader("Sensitivity Matrix: Success Odds vs. MRV_t")
    prob_grid = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
    mrv_multipliers = [0.5, 0.75, 1.0, 1.5, 2.0]
    mrv_grid = [round(mrv_t * m, 2) for m in mrv_multipliers]

    matrix_data = {}
    for m_val in mrv_grid:
        col_label = f"MRV ${m_val:,.2f}"
        col_vals = []
        for p_val in prob_grid:
            fv = nav_0 + ((p_val * m_val) - ((1.0 - p_val) * (nav_0 * d_rate))) / ((1.0 + r) ** t_years)
            col_vals.append(f"${fv:,.2f}")
        matrix_data[col_label] = col_vals

    sens_df = pd.DataFrame(matrix_data, index=[f"{int(p*100)}% Odds" for p in prob_grid])
    st.dataframe(sens_df, use_container_width=True)
# Disclaimer added DEC6,2026
st.divider()
st.caption(
    "**Disclaimer:** This application and the underlying MCAV model are provided for "
    "academic, research, and educational purposes only. Nothing generated by this tool "
    "constitutes financial, investment, or trading advice."
)

