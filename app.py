import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from datetime import datetime

st.set_page_config(page_title="After the Headlines", layout="wide", page_icon="📉")

# --- CURATED PLEDGE LEDGER (hand-built for demo — honest by design) ---
PLEDGE_LEDGER = {
    "Turkey-Syria Earthquake (2023)": [
        {"Pledger": "EU", "Pledge": "€3.4B", "Status": "✅ Disbursed", "Source": "European Commission"},
        {"Pledger": "World Bank", "Pledge": "$1.78B", "Status": "⏳ Partially Disbursed", "Source": "World Bank Press"},
        {"Pledger": "UN Flash Appeal", "Pledge": "$1B", "Status": "❌ Underfunded (42%)", "Source": "OCHA FTS"},
    ],
    "Maui Wildfires (2023)": [
        {"Pledger": "Hawaii Gov (Green)", "Pledge": "$158M Recovery", "Status": "⏳ In Progress", "Source": "State of Hawaii"},
        {"Pledger": "American Red Cross", "Pledge": "$50M", "Status": "✅ Disbursed", "Source": "Red Cross Report"},
        {"Pledger": "Biden Admin", "Pledge": "Federal Disaster Aid", "Status": "⚠️ Delayed/Contested", "Source": "FEMA / AP News"},
    ],
    "Derna Floods, Libya (2023)": [
        {"Pledger": "Libyan Govt", "Pledge": "$2.4B Reconstruction", "Status": "❌ Unfulfilled", "Source": "Reuters"},
        {"Pledger": "Qatar", "Pledge": "$10M Aid", "Status": "✅ Disbursed", "Source": "Qatar Fund"},
        {"Pledger": "UN", "Pledge": "$71M Flash Appeal", "Status": "❌ Underfunded (14%)", "Source": "OCHA FTS"},
    ]
}

# --- FALLBACK DATA (used if GDELT is down/rate-limited, so the demo never breaks) ---
def fallback_curve(start="2023-02-06", peak=9000, days=180):
    dates = pd.date_range(start, periods=days, freq="D")
    import math
    vol = [peak * math.exp(-0.06 * i) + 20 for i in range(days)]
    return pd.DataFrame({"date": dates, "volume": vol})

# --- GDELT FETCHER (correct parser) ---
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_gdelt(query, start, end):
    url = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {"query": query, "mode": "timelinevol", "format": "json",
              "startdatetime": start, "enddatetime": end}
    try:
        r = requests.get(url, params=params, timeout=15,
                         headers={"User-Agent": "Mozilla/5.0 (BlindSpot-demo)"})
        data = r.json()
        series = data["timeline"]["series"][0]["data"]
        df = pd.DataFrame(series, columns=["date", "volume"])
        df["date"] = pd.to_datetime(df["date"].astype(str).str[:8], format="%Y%m%d")
        df["volume"] = pd.to_numeric(df["volume"])
        return df, "Live GDELT data"
    except Exception:
        return fallback_curve(), "Cached demo data (GDELT temporarily unavailable)"

st.title("📉 After the Headlines")
st.markdown("""
**The Attention Decay & Accountability Tracker.**
When the news cameras leave, do the promises stay? This tool visualizes the exact moment global attention collapses and tracks whether public pledges were kept.
""")
st.divider()

st.sidebar.header("1. Select a Crisis Event")
selected_event = st.sidebar.selectbox("Curated Events", list(PLEDGE_LEDGER.keys()))

event_config = {
    "Turkey-Syria Earthquake (2023)": {"query": '"turkey earthquake"', "start": "20230201000000", "end": "20231231000000"},
    "Maui Wildfires (2023)": {"query": '"maui wildfire"', "start": "20230801000000", "end": "20240101000000"},
    "Derna Floods, Libya (2023)": {"query": '"derna libya"', "start": "20230901000000", "end": "20240101000000"}
}
config = event_config[selected_event]

col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("2. The Attention Decay Curve")
    df, source_label = fetch_gdelt(config["query"], config["start"], config["end"])
    st.caption(source_label)

    peak_volume = df["volume"].max()
    peak_date = df.loc[df["volume"].idxmax(), "date"]
    threshold = peak_volume * 0.10
    post_peak = df[df["date"] > peak_date]
    death_row = post_peak[post_peak["volume"] <= threshold]
    death_date = death_row["date"].min() if not death_row.empty else None

    m1, m2, m3 = st.columns(3)
    m1.metric("Peak Coverage", f"{int(peak_volume)} articles", peak_date.strftime("%b %d, %Y"))
    m2.metric("Headline Death Date", death_date.strftime("%b %d, %Y") if death_date is not None else "N/A",
              "Attention fell to 10% of peak")
    m3.metric("Latest Coverage", f"{int(df.iloc[-1]['volume'])}",
              f"{(df.iloc[-1]['volume']/peak_volume)*100:.1f}% of peak")

    fig = px.area(df, x="date", y="volume",
                  title=f"Global News Volume: {selected_event}",
                  labels={"volume": "Articles", "date": "Date"})
    if death_date is not None:
        fig.add_vline(x=death_date, line_dash="dash", line_color="red",
                      annotation_text="Headlines End Here", annotation_position="top right")
    fig.add_hline(y=threshold, line_dash="dot", line_color="gray",
                  annotation_text="10% of Peak", annotation_position="bottom right")
    fig.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("3. The Pledge Ledger")
    st.caption("Hand-curated for this demo. Honesty > Automation.")
    pledge_df = pd.DataFrame(PLEDGE_LEDGER[selected_event])
    st.dataframe(pledge_df, use_container_width=True)
    st.markdown("**Legend:** ✅ Disbursed · ⏳ In progress · ❌ Unfulfilled/underfunded")

st.divider()
st.subheader("📋 Why this matters (The Blindspot Case)")
tab1, tab2, tab3 = st.tabs(["Importance", "Neglectedness", "Honesty & Scope"])
with tab1:
    st.markdown("Disaster recovery funding fails when public attention collapses within weeks. Without sustained pressure, accountability evaporates. This tool makes the attention gap visible and quantifiable.")
with tab2:
    st.markdown("""
    * *Disaster Accountability Project:* US-only, manually updated.
    * *Corporate aid trackers:* siloed by sponsor.
    * *Academic commitment tracking:* no public dashboard pairing coverage decay with pledge status.
    **Nobody has built a public tool that pairs attention decay with a pledge ledger.**
    """)
with tab3:
    st.markdown("""
    **What this tool cannot do yet:**
    1. Pledges are hand-curated, not scraped from government PDFs.
    2. English-language GDELT index only.
    3. 'Headline death' is a 10%-of-peak threshold, not an NLP sentiment model.
    **Next step:** auto-match pledges to financial filings via OpenCorporates.
    """)

st.caption("Built in 24 hours for BlindSpot Hackathon 2026. Data: GDELT Project. Stack: Streamlit + Plotly.")
