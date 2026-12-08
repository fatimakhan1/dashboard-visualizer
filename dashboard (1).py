import streamlit as st
import pandas as pd

st.set_page_config(page_title="Wateen HR Dashboard", layout="wide")
st.title("Wateen HR Dashboard")

FILE = "ops_data.xlsx"

# find the clean sheet, whatever capital letters it uses
sheets = pd.ExcelFile(FILE).sheet_names
clean_name = [s for s in sheets if s.strip().lower() in ("clean", "clean_data")][0]

df = pd.read_excel(FILE, sheet_name=clean_name)

st.write("Sheet used:", clean_name)
st.write("Rows loaded:", len(df))
st.write("Columns found:", list(df.columns))
st.dataframe(df)
