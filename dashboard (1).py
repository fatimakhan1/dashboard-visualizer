import os
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
import calc, chat

load_dotenv()
st.set_page_config(page_title="Wateen HR Operations Dashboard", layout="wide")
LIME, BLACK = "#9AC24F", "#0A0A0A"
st.markdown(f"""
<style>
.banner {{background:{BLACK};padding:16px 22px;border-radius:6px;margin-bottom:12px}}
.banner h1 {{color:{LIME};font-size:26px;margin:0}}
.banner p {{color:#fff;font-size:13px;margin:4px 0 0 0}}
[data-testid="stMetric"] {{background:{BLACK};padding:12px 16px;border-radius:6px}}
[data-testid="stMetricLabel"] p {{color:{LIME};font-size:12px;text-transform:uppercase}}
[data-testid="stMetricValue"] {{color:#fff}}
</style>
<div class="banner"><h1>Wateen HR Operations Dashboard</h1>
<p>Synthetic training data. Group figures only. Ask the data in plain words.</p></div>""", unsafe_allow_html=True)

HERE = os.path.dirname(os.path.abspath(__file__))
with st.sidebar:
    st.header("Data")
    up = st.file_uploader("Excel file with a Clean sheet", type=["xlsx"])
    try:
        mine = os.path.join(HERE, "ops_data.xlsx")
        default = mine if os.path.exists(mine) else os.path.join(HERE, "sample_clean.xlsx")
        df = calc.load_data(up if up else default)
    except Exception as e:
        st.error(str(e)); st.stop()
    st.caption(f"{len(df)} employees loaded" + (" (sample data)" if not up else ""))
    st.header("Filters")
    last = df["Leaving Date"].max()
    months = [f"{calc.MONTHS[m-1]} 2026" for m in range(1, last.month + 1)]
    month = st.selectbox("Month", months, index=len(months) - 1)
    dept = st.selectbox("Department", ["All"] + sorted(df["Department"].dropna().unique()))
    grade = st.selectbox("Grade", ["All"] + sorted(df["Grade"].dropna().unique()))
    loc = st.selectbox("Location", ["All"] + sorted(df["Location"].dropna().unique()))

s, e = calc.month_bounds(month)
ytd_s = s.replace(month=1)
m = calc.kpis(df, s, e, dept, grade, loc)
y = calc.kpis(df, ytd_s, e, dept, grade, loc)

tab_dash, tab_chat = st.tabs(["Dashboard", "Ask the data"])

with tab_dash:
    st.caption(f"{month} · Department: {dept} · Grade: {grade} · Location: {loc}")
    c = st.columns(5)
    c[0].metric("Resignations (month)", m["resignations"]); c[0].caption(f"Year to date: {y['resignations']}")
    c[1].metric("Turnover rate (month)", f"{m['turnover_rate_pct']}%"); c[1].caption(f"Year to date: {y['turnover_rate_pct']}%")
    c[2].metric("Retention rate (month)", f"{m['retention_rate_pct']}%"); c[2].caption(f"Year to date: {y['retention_rate_pct']}%")
    c[3].metric("Average tenure (years)", m["average_tenure_years"]); c[3].caption(f"Headcount: {m['closing_headcount']}")
    c[4].metric("Early leavers (month)", m["early_leavers"]); c[4].caption(f"Year to date: {y['early_leavers']}")
    a, b = st.columns(2)
    with a:
        st.subheader("Leavers by month")
        lm = calc.leavers_by_month(df, 2026, dept, grade, loc)
        st.bar_chart(pd.DataFrame({"Leavers": list(lm.values())}, index=[f"{i+1:02d} {k[:3]}" for i, k in enumerate(lm)]), color=BLACK)
    with b:
        st.subheader("Leavers by department (year to date)")
        ld = calc.leavers_by_department(df, ytd_s, e, grade, loc)
        st.bar_chart(pd.Series(ld, name="Leavers"), color=LIME, horizontal=True)
    st.subheader("Why people left (year to date)")
    lt = calc.leavers_by_type(df, ytd_s, e, dept, grade, loc)
    st.bar_chart(pd.Series(lt, name="Leavers"), color=LIME)

with tab_chat:
    try:
        secret_key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        secret_key = None
    key = secret_key or os.getenv("GROQ_API_KEY") or st.sidebar.text_input("Groq API key", type="password")
    if not key:
        st.info("Add your Groq key in the .env file or in the sidebar to use the chat."); st.stop()
    from groq import Groq
    client = Groq(api_key=key)
    st.caption("The AI does not calculate. It asks the sheet for the numbers, then explains them. Open 'How I got this' under any answer to check.")
    st.session_state.setdefault("chat", [])
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("used"):
                with st.expander("How I got this"):
                    for u in msg["used"]: st.code(f"{u['tool']}({u['args']})\n-> {u['result']}", language="text")
    q = None
    if st.button("Write the monthly summary"):
        prev = f"{calc.MONTHS[(s.month - 2) % 12]} 2026"
        q = chat.SUMMARY_PROMPT.format(month=month, prev=prev)
    typed = st.chat_input("Ask a question, for example: Which department had the most leavers this year?")
    q = typed or q
    if q:
        history = [{"role": h["role"], "content": h["content"]} for h in st.session_state.chat]
        st.session_state.chat.append({"role": "user", "content": q if typed else f"Write the monthly summary for {month}."})
        with st.chat_message("user"): st.markdown(st.session_state.chat[-1]["content"])
        with st.chat_message("assistant"):
            with st.spinner("Checking the sheet..."):
                try:
                    answer, used = chat.ask(client, df, history, q)
                except Exception as ex:
                    answer, used = f"Something went wrong talking to Groq: {ex}", []
            st.markdown(answer)
            if used:
                with st.expander("How I got this"):
                    for u in used: st.code(f"{u['tool']}({u['args']})\n-> {u['result']}", language="text")
        st.session_state.chat.append({"role": "assistant", "content": answer, "used": used})
    if st.session_state.chat and st.button("Clear chat"):
        st.session_state.chat = []; st.rerun()
