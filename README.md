# NSE Pre-Open Market — Golden Combination Scanner

A Streamlit app that ranks NSE pre-open market stocks using:

```
Score = Rank(%CHNG) + Rank(Final Quantity) + Rank(Value ₹ Cr)
(Lower total score = Better)
```

Upload the CSV you download from the [NSE Pre-Open Market page](https://www.nseindia.com/market-data/pre-open-market-cotation)
(named `MW-Pre-Open-Market-*.csv`) and the app gives you:

- A ranked summary table (Rank / %CHNG / Final Quantity / Value / Combined Score / Comment)
- A premarket movement bar chart and market-breadth donut chart
- A conviction-weighted watchlist
- Near-circuit-limit warnings (≥9% move)
- Adjustable filters (min %CHNG, min quantity, min value)
- CSV export of the filtered/ranked results

## Project structure

```
.
├── app.py              # Main Streamlit app
├── requirements.txt    # Python dependencies
├── .gitignore
└── README.md
```

## Run locally

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`.

## Deploy on Streamlit Community Cloud

1. Push this folder to a **public** (or private, on a paid plan) GitHub repo.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app** → select your repo, branch, and set the main file path to `app.py`.
4. Click **Deploy**.

No secrets or API keys are required — this app works entirely from an uploaded CSV,
so it isn't affected by NSE's datacenter-IP blocking (unlike a live-API version).

## Getting the input CSV

1. Go to the NSE Pre-Open Market page.
2. Select your segment (Nifty 50, Nifty Next 50, F&O, etc.).
3. During the 9:00–9:15 AM IST pre-open window, click **Download (.csv)**.
4. Upload the downloaded file in the app.

## Disclaimer

This tool provides descriptive market data for informational purposes only.
It is **not investment advice**. Always verify live price/quantity data before
placing any trade.
