import streamlit as st
from datetime import datetime, timedelta
import json
import os
import pandas as pd

st.set_page_config(page_title="Taschengeld Tracker", layout="centered")

DATA_FILE = "taschengeld_data.json"

# ----------------------------
# LOAD / SAVE
# ----------------------------
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            data = json.load(f)

        # 🔧 MIGRATION: old format → new format
        if "children" not in data:
            data = {
                "interest_rate": data.get("interest_rate", 0.01),
                "children": {
                    "Child 1": {
                        "balance": data.get("balance", 0.0),
                        "transactions": data.get("transactions", []),
                        "last_interest": datetime.now().isoformat()
                    }
                }
            }

        # convert timestamps
        for name in data["children"]:
            data["children"][name]["last_interest"] = datetime.fromisoformat(
                data["children"][name]["last_interest"]
            )

        return data

    return {
        "interest_rate": 0.01,
        "children": {
            "Child 1": {
                "balance": 0.0,
                "transactions": [],
                "last_interest": datetime.now()
            }
        }
    }


def save_data():
    data = {
        "interest_rate": st.session_state.interest_rate,
        "children": {}
    }

    for name, c in st.session_state.children.items():
        data["children"][name] = {
            "balance": c["balance"],
            "transactions": c["transactions"],
            "last_interest": c["last_interest"].isoformat()
        }

    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)


# ----------------------------
# INIT
# ----------------------------
if "loaded" not in st.session_state:
    data = load_data()
    st.session_state.interest_rate = data["interest_rate"]
    st.session_state.children = data["children"]
    st.session_state.loaded = True

# ----------------------------
# TITLE
# ----------------------------
st.title("💰 Taschengeld Tracker")

# ----------------------------
# CHILD SELECTOR
# ----------------------------
child_names = list(st.session_state.children.keys())
selected_child = st.selectbox("👶 Select child", child_names)
child = st.session_state.children[selected_child]

# ----------------------------
# TIME SIMULATION
# ----------------------------
#st.subheader("⏳ Time Simulation")
#use_sim = st.checkbox("Use simulated date")

#if use_sim:
#    sim_date = st.date_input("Select date")
#    now = datetime.combine(sim_date, datetime.min.time())
#else:
now = datetime.now()

# ----------------------------
# INTEREST RATE
# ----------------------------
st.subheader("📈 Weekly Interest Rate")
rate = st.slider(
    "Interest (%)",
    0.0, 10.0,
    st.session_state.interest_rate * 100,
    0.1
)
st.session_state.interest_rate = rate / 100

# ----------------------------
# APPLY INTEREST (FIXED)
# ----------------------------
interest_applied = False

while (now - child["last_interest"]).days >= 7:
    interest = child["balance"] * st.session_state.interest_rate
    child["balance"] += interest

    child["transactions"].append({
        "date": child["last_interest"].strftime("%Y-%m-%d"),
        "type": "Interest",
        "amount": round(interest, 2)
    })

    child["last_interest"] += timedelta(days=7)
    interest_applied = True

if interest_applied:
    save_data()

# ----------------------------
# BALANCE
# ----------------------------
st.subheader("💵 Balance")
st.metric("Current Balance (€)", round(child["balance"], 2))

# ----------------------------
# MONTHLY INTEREST (€)
# ----------------------------
def monthly_interest_euro(balance, weekly_rate):
    monthly_growth = (1 + weekly_rate) ** 4 - 1
    return balance * monthly_growth

st.subheader("💶 Monthly Interest (Forecast)")

monthly_income = monthly_interest_euro(
    child["balance"],
    st.session_state.interest_rate
)

st.metric(
    label="Estimated Interest per Month",
    value=f"{monthly_income:.2f} €"
)

st.caption("Assumes no deposits/withdrawals, only compound interest.")

# ----------------------------
# ADD MONEY
# ----------------------------
st.subheader("➕ Add Money")
deposit = st.number_input("Deposit (€)", min_value=0.0, step=1.0)

if st.button("Add"):
    if deposit > 0:
        child["balance"] += deposit
        child["transactions"].append({
            "date": now.strftime("%Y-%m-%d"),
            "type": "Deposit",
            "amount": deposit
        })
        save_data()
        st.success("Added money")

# ----------------------------
# WITHDRAW
# ----------------------------
st.subheader("➖ Withdraw Money")
withdraw = st.number_input("Withdraw (€)", min_value=0.0, step=1.0)

if st.button("Withdraw"):
    if withdraw > child["balance"]:
        st.error("Not enough balance!")
    elif withdraw > 0:
        child["balance"] -= withdraw
        child["transactions"].append({
            "date": now.strftime("%Y-%m-%d"),
            "type": "Withdraw",
            "amount": -withdraw
        })
        save_data()
        st.success("Withdrawn")

# ----------------------------
# FORECAST GRAPH
# ----------------------------
def generate_forecast(balance, weekly_rate, weeks=52):
    values = []
    current = balance

    for week in range(weeks + 1):
        values.append({"week": week, "amount": current})
        current += current * weekly_rate

    return pd.DataFrame(values)

st.subheader("📊 1-Year Forecast")

forecast_df = generate_forecast(
    child["balance"],
    st.session_state.interest_rate
)

st.line_chart(forecast_df.set_index("week"))

# ----------------------------
# TRANSACTIONS
# ----------------------------
st.subheader("📜 Transactions")
st.write(child["transactions"])

# ----------------------------
# ADD CHILD
# ----------------------------
st.subheader("➕ Add New Child")
new_child = st.text_input("Child name")

if st.button("Create Child"):
    if new_child and new_child not in st.session_state.children:
        st.session_state.children[new_child] = {
            "balance": 0.0,
            "transactions": [],
            "last_interest": datetime.now()
        }
        save_data()
        st.success(f"Created {new_child}")

# ----------------------------
# DEBUG
# ----------------------------
with st.expander("🔍 Debug Info"):
    st.write("Last interest:", child["last_interest"])