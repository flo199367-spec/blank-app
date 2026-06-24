import streamlit as st
from datetime import datetime, timedelta, timezone
import pandas as pd
from supabase import create_client

# ----------------------------
# SUPABASE
# ----------------------------
supabase = create_client(
    st.secrets["SUPABASE_URL"],
    st.secrets["SUPABASE_KEY"]
)

st.set_page_config(page_title="Taschengeld Tracker", layout="centered")


try:
    res = supabase.table("settings").select("*").limit(1).execute()
except Exception as e:
    st.error("❌ Supabase connection failed")
    st.exception(e)

# ----------------------------
# LOAD DATA
# ----------------------------
def load_data():
    settings = supabase.table("settings") \
        .select("*") \
        .eq("key", "interest_rate") \
        .execute().data

    children_res = supabase.table("children").select("*").execute()

    interest_rate = float(settings[0]["value"]) if settings else 0.01

    children_res = supabase.table("children").select("*").execute().data
    tx_res = supabase.table("transactions").select("*").execute().data

    # group transactions by child
    tx_by_child = {}
    for tx in tx_res:
        tx_by_child.setdefault(tx["child_name"], []).append(tx)

    children = {}

    for c in children_res:
        children[c["name"]] = {
            "balance": c["balance"],
            "last_interest": datetime.fromisoformat(c["last_interest"]),
            "transactions": tx_by_child.get(c["name"], [])
        }

    return {
        "interest_rate": interest_rate,
        "children": children
    }


# ----------------------------
# SAVE DATA
# ----------------------------
def save_child(name, child):
    supabase.table("children").upsert({
        "name": name,
        "balance": child["balance"],
        "last_interest": child["last_interest"].isoformat()
    }).execute()


def add_transaction(name, tx):
    supabase.table("transactions").insert({
        "child_name": name,
        "date": tx["date"],
        "type": tx["type"],
        "amount": tx["amount"]
    }).execute()


def save_interest_rate(rate):
    supabase.table("settings").upsert({
        "key": "interest_rate",
        "value": str(rate)
    }).execute()


# ----------------------------
# INIT SESSION STATE
# ----------------------------
if "loaded" not in st.session_state:
    data = load_data()
    st.session_state.interest_rate = data["interest_rate"]
    st.session_state.children = data["children"]
    st.session_state.loaded = True


# ----------------------------
# UI SETUP
# ----------------------------
st.title("💰 Taschengeld Tracker")

children = st.session_state.children
child_names = list(children.keys())

if not children:
    st.warning("No children found. Please create one first.")
    st.stop()

selected_child = st.selectbox("👶 Select child", child_names)
child = children[selected_child]

now = datetime.now(timezone.utc)


# ----------------------------
# INTEREST RATE
# ----------------------------
st.subheader("📈 Weekly Interest Rate")

rate_pct = st.slider(
    "Interest (%)",
    0.0,
    10.0,
    st.session_state.interest_rate * 100,
    0.1
)

new_rate = rate_pct / 100

if st.button("Save interest rate"):
    st.session_state.interest_rate = new_rate
    save_interest_rate(new_rate)
    st.success("Saved")


# ----------------------------
# APPLY INTEREST (SAFE VERSION)
# ----------------------------
weeks_due = (now - child["last_interest"]).days // 7

for _ in range(weeks_due):
    interest = child["balance"] * st.session_state.interest_rate
    child["balance"] += interest

    tx = {
        "date": child["last_interest"].strftime("%Y-%m-%d"),
        "type": "Interest",
        "amount": round(interest, 2)
    }

    child["transactions"].append(tx)
    add_transaction(selected_child, tx)

    child["last_interest"] += timedelta(days=7)

if weeks_due > 0:
    save_child(selected_child, child)


# ----------------------------
# BALANCE
# ----------------------------
st.subheader("💵 Balance")
st.metric("Current Balance (€)", round(child["balance"], 2))


# ----------------------------
# FORECAST
# ----------------------------
def forecast(balance, rate, weeks=52):
    data = []
    for w in range(weeks + 1):
        data.append({"week": w, "amount": balance * (1 + rate) ** w})
    return pd.DataFrame(data)


st.subheader("📊 1-Year Forecast")

df = forecast(child["balance"], st.session_state.interest_rate)
st.line_chart(df.set_index("week"))


# ----------------------------
# ADD MONEY
# ----------------------------
st.subheader("➕ Add Money")

deposit = st.number_input("Deposit (€)", min_value=0.0, step=1.0, key="deposit")

if st.button("Add Money"):
    if deposit > 0:
        child["balance"] += deposit

        tx = {
            "date": now.strftime("%Y-%m-%d"),
            "type": "Deposit",
            "amount": deposit
        }

        child["transactions"].append(tx)

        save_child(selected_child, child)
        add_transaction(selected_child, tx)

        st.success("Added money")
        st.rerun()


# ----------------------------
# WITHDRAW
# ----------------------------
st.subheader("➖ Withdraw Money")

withdraw = st.number_input("Withdraw (€)", min_value=0.0, step=1.0, key="withdraw")

if st.button("Withdraw Money"):
    if withdraw > child["balance"]:
        st.error("Not enough balance!")
    elif withdraw > 0:
        child["balance"] -= withdraw

        tx = {
            "date": now.strftime("%Y-%m-%d"),
            "type": "Withdraw",
            "amount": -withdraw
        }

        child["transactions"].append(tx)

        save_child(selected_child, child)
        add_transaction(selected_child, tx)

        st.success("Withdrawn")
        st.rerun()


# ----------------------------
# TRANSACTIONS
# ----------------------------
st.subheader("📜 Transactions")
st.dataframe(child["transactions"])


# ----------------------------
# ADD CHILD
# ----------------------------
st.subheader("➕ Add New Child")

new_child = st.text_input("Child name")

if st.button("Create Child"):
    if new_child and new_child not in children:

        children[new_child] = {
            "balance": 0.0,
            "transactions": [],
            "last_interest": now
        }

        supabase.table("children").insert({
            "name": new_child,
            "balance": 0.0,
            "last_interest": now.isoformat()
        }).execute()

        st.success(f"Created {new_child}")
        st.rerun()


# ----------------------------
# DEBUG
# ----------------------------
with st.expander("🔍 Debug Info"):
    st.write(st.session_state)