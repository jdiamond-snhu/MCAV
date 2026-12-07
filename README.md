# MCAV
Milestone Contingent Asset Valuation model v2
Copyright Jeff Diamond, December 2, 2026.
An interactive **Streamlit** valuation application built around a **real-options, expected-value framework** for clinical-stage biotechs, early-stage startups, and contract-driven growth stocks.

---

## 🧮 Core Valuation Formula

$$\text{Fair Value}_0 = \text{NAV}_0 + \frac{(P_{\text{success}, t} \times \text{MRV}_t) - ((1 - P_{\text{success}, t}) \times (\text{NAV}_0 \times D%\%))}{(1 + r)^t}$$

### Variable Definitions

| Variable | Name | Description |
| :--- | :--- | :--- |
| **`NAV₀`** | Net Cash / Asset Floor Today | `(Cash & Short-Term Investments − Total Debt) ÷ Fully Diluted Shares` at `t = 0`. |
| **`P_success,t`** | Milestone Success Odds | Estimated probability (`0%–100%`) that the upcoming trial readout or commercial contract succeeds. |
| **`MRV_t`** | Milestone Re-Valuation | Incremental per-share value added **above `NAV₀`** if the milestone hits. |
| **`D%`** | Failure Dilution Haircut | 10% step percentage (`10%–100%`) of `NAV₀` destroyed by discounted rescue financing if the milestone misses (`1 − P_success,t`). |
| **`r`** | Annual Discount Rate | Required annual rate of return / risk hurdle rate (typically `12%–15%` for clinical biotechs). |
| **`t`** | Time to Milestone | Expected time in years until the catalyst occurs (e.g., `0.5` for 6 months). |

---

## ✨ Features

* **Live Yahoo Finance Auto-Fill:** Enter any stock ticker in the sidebar and click **Fetch** to automatically populate the current market price (`P₀`), cash, total debt, and share count.
* **Three-Scenario Output Dashboard:** Displays **Bull Target** (`NAV₀ + MRV_t`), **Risk-Adjusted Fair Value₀**, and **Downside Floor** (`NAV₀ − Dilution Cost`) side-by-side.
* **Heavy-Lifting Split Indicator:** Shows what percentage of `Fair Value₀` comes from tangible balance-sheet safety (`NAV₀`) versus future milestone upside.
* **Live Sensitivity Matrix:** Dynamically recalculates `Fair Value₀` across varying success probabilities (`P_success,t`) and dilution haircuts (`D%`).
* **Multi-Stock Comparison Watchlist:** Compare multiple stocks in an editable data grid, refresh live prices in one click, rank by implied upside, and **export/import watchlists via CSV**.

---

## 🚀 Quick Start & Streamlit Deployment

### Run Locally
```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd jdiamond-snhu/MCAV
pip install -r requirements.txt
streamlit run MACV.py
```

### Deploy on Streamlit Community Cloud
1. Push `app.py`, `requirements.txt`, and `README.md` to your GitHub repository.
2. Sign in to [share.streamlit.io](https://share.streamlit.io) with your GitHub account.
3. Click **New app**, select your repository and branch, set **Main file path** to `app.py`, and click **Deploy**.

---
@techreport{DiamondMCAV2026,
  author      = {Jeff Diamond},
  title       = {Milestone Contingent Asset Valuation (MCAV) Model: A NAV anchored Framework for Calculating Pricing of Pre-Revenue Equities.},
  institution = {SSRN Working Paper},
  year        = {2026},
  number      = {7794298}, 
  url         = {https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7794298}
}
## ⚠️ Disclaimer
This tool is provided for educational and analytical modeling purposes only and does not constitute financial or investment advice.

