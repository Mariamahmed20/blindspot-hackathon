import streamlit as st
import pandas as pd
import plotly.express as px
import requests
import math
from datetime import datetime

st.set_page_config(page_title="After the Headlines", layout="wide", page_icon="📉")
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
HEADERS = {"User-Agent": "Mozilla/5.0 (BlindSpot)"}

def fallback_curve(start="2023-09-08", peak=8000, days=150):
    dates = pd.date_range(start, periods=days, freq="D")
    vol = [peak * math.exp(-0.05 * i) + 25 for i in range(days)]
    return pd.DataFrame({"date": dates, "volume": vol})

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_timeline(query, start, end):
    p = {"query": query, "mode": "timelinevol", "format": "json",
         "startdatetime": start, "enddatetime": end}
    try:
        d = requests.get(GDELT, params=p, timeout=15, headers=HEADERS).json()
        s = d["timeline"]["series"][0]["data"]
        df = pd.DataFrame(s, columns=["date", "volume"])
        df["date"] = pd.to_datetime(df["date"].astype(str).str[:8], format="%Y%m%d")
        df["volume"] = pd.to_numeric(df["volume"])
        if len(df) > 5 and df["volume"].max() > 0:
            return df, "Live GDELT data"
    except Exception:
        pass
    return fallback_curve(), "Demo curve — live query returned nothing (check spelling / try broader words)"

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_pledge_articles(query, start, end):
    p = {"query": f'{query} pledged OR promised OR donated OR aid',
         "mode": "artlist", "format": "json",
         "startdatetime": start, "enddatetime": end, "maxrecords": 25}
    try:
        d = requests.get(GDELT, params=p, timeout=15, headers=HEADERS).json()
        rows = [{"Date": str(a.get("seendate",""))[:8],
                 "Headline": a.get("title","")[:120],
                 "Source": a.get("domain",""),
                 "Link": a.get("url","")} for a in d.get("articles", [])[:25]]
        return pd.DataFrame(rows)
    except Exception:
        return pd.DataFrame()

st.title("📉 After the Headlines")
st.markdown("**Type any crisis. See the day the world stopped caring — and every promise the news recorded.**")
st.divider()

st.sidebar.header("1. Pick any event")
event = st.sidebar.text_input("Event", "libya floods")
start_d = st.sidebar.date_input("Start date", datetime(2023, 9, 1))
end_d = datetime.now()
start = start_d.strftime("%Y%m%d") + "000000"
end = end_d.strftime("%Y%m%d") + "235959"
q = event  # NO forced quotes -> implicit AND, much more forgiving

c1, c2 = st.columns([2, 1])
with c1:
    st.subheader("2. Attention decay")
    df, src = fetch_timeline(q, start, end)
    st.caption(src)
    peak = df["volume"].max(); pdate = df.loc[df["volume"].idxmax(), "date"]
    thr = peak * 0.10; post = df[df["date"] > pdate]
    dd = post[post["volume"] <= thr]["date"].min()
    m1, m2, m3 = st.columns(3)
    m1.metric("Peak coverage", f"{int(peak)}")
    m2.metric("Headlines died", dd.strftime("%b %d, %Y") if pd.notna(dd) else "N/A")
    m3.metric("Now", f"{int(df.iloc[-1]['volume'])}", f"{(df.iloc[-1]['volume']/peak)*100:.1f}% of peak")
    fig = px.area(df, x="date", y="volume", labels={"volume": "Articles"})
    if pd.notna(dd):
        fig.add_vline(x=dd, line_dash="dash", line_color="red", annotation_text="Headlines end")
    fig.update_layout(template="plotly_white", height=380)
    st.plotly_chart(fig, use_container_width=True)

with c2:
    st.subheader("3. Live pledge evidence")
    arts = fetch_pledge_articles(q, start, end)
    if not arts.empty:
        st.metric("Pledge articles found", len(arts))
        for _, r in arts.iterrows():
            st.markdown(f"**{r['Date']}** · [{r['Headline']}]({r['Link']}) — *{r['Source']}*")
    else:
        st.info("No pledge articles matched. The tool reports this honestly.")

st.divider()
st.subheader("4. Generate an accountability report")
report = f"""# Accountability Report: {event}
Generated: {datetime.now().date()}  ({src})
- Peak coverage: {int(peak)} articles on {pdate.date()}
- Coverage fell to 10% of peak on: {dd.date() if pd.notna(dd) else 'N/A'}
- Current coverage: {int(df.iloc[-1]['volume'])} ({(df.iloc[-1]['volume']/peak)*100:.1f}% of peak)
Pledge articles found: {len(arts)}
"""
st.download_button("Download report (for journalists/NGOs)", report,
                   file_name=f"{event.replace(' ','_')}_report.md", mime="text/markdown")
st.caption("BlindSpot 2026 · Data: GDELT · Stack: Streamlit + Plotly")
