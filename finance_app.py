import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth

# ─────────────────────────────────────────────
# DB SETUP
# ─────────────────────────────────────────────
DB_FILE = "finance.db"

def get_conn():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_balance (
            username TEXT PRIMARY KEY,
            balance REAL NOT NULL DEFAULT 0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS salary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            month TEXT NOT NULL,
            amount REAL NOT NULL,
            UNIQUE(username, month)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS monthly_expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            month TEXT NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            is_fixed INTEGER NOT NULL DEFAULT 1
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS daily_expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            date TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS savings_goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            name TEXT NOT NULL,
            target_amount REAL NOT NULL,
            current_amount REAL NOT NULL DEFAULT 0,
            created_date TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────
def load_config_from_secrets():
    try:
        config = {
            "credentials": {"usernames": {}},
            "cookie": {
                "name": st.secrets["cookie"]["name"],
                "key": st.secrets["cookie"]["key"],
                "expiry_days": st.secrets["cookie"]["expiry_days"],
            },
        }
        for uname, udata in st.secrets["credentials"]["usernames"].items():
            config["credentials"]["usernames"][uname] = {
                "name": udata["name"],
                "password": udata["password"],
                "email": udata.get("email", ""),
            }
        return config
    except Exception:
        with open("config.yaml") as f:
            return yaml.load(f, Loader=SafeLoader)

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="💶 Personal Finance Manager",
    page_icon="💶",
    layout="wide",
)

# ─────────────────────────────────────────────
# RUN AUTH
# ─────────────────────────────────────────────
config = load_config_from_secrets()

authenticator = stauth.Authenticate(
    config["credentials"],
    config["cookie"]["name"],
    config["cookie"]["key"],
    config["cookie"]["expiry_days"],
)

name, auth_status, username = authenticator.login(
    fields={
        "Form name": "🔐 Personal Finance Manager — Login",
        "Username": "Username",
        "Password": "Password",
        "Login": "Login",
    }
)

if auth_status is False:
    st.error("❌ Incorrect username or password.")
    st.stop()
elif auth_status is None:
    st.warning("👆 Please enter your username and password to continue.")
    st.info("💡 Your personal finance data is private and secured per account.")
    st.stop()

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"### 👋 Welcome, **{name}**")
    st.caption(f"Logged in as `{username}`")
    st.divider()
    authenticator.logout("🚪 Logout", location="sidebar")
    st.divider()
    st.caption("💶 Personal Finance Manager")

# ─────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────
CATEGORIES = [
    "🏠 Housing & Rent",
    "⚡ Utilities & Bills",
    "🛒 Groceries & Food",
    "🍽️ Dining & Restaurants",
    "🚗 Transportation",
    "🏥 Health & Medical",
    "🎬 Entertainment & Leisure",
    "👕 Clothing & Apparel",
    "📚 Education & Learning",
    "💻 Technology & Subscriptions",
    "🧴 Personal Care",
    "💰 Savings & Investments",
    "🎁 Gifts & Donations",
    "🐾 Pets",
    "📦 Other",
]

FIXED_EXPENSE_SUGGESTIONS = {
    "Rent / Mortgage": "🏠 Housing & Rent",
    "Electricity": "⚡ Utilities & Bills",
    "Water": "⚡ Utilities & Bills",
    "Gas": "⚡ Utilities & Bills",
    "Internet": "💻 Technology & Subscriptions",
    "Mobile Phone": "💻 Technology & Subscriptions",
    "Netflix / Streaming": "🎬 Entertainment & Leisure",
    "Gym Membership": "🏥 Health & Medical",
    "Insurance": "🏥 Health & Medical",
    "Loan / Credit Installment": "💰 Savings & Investments",
    "Car Installment": "🚗 Transportation",
    "Spotify / Music": "🎬 Entertainment & Leisure",
}

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def month_options(n=24):
    months = []
    today = date.today()
    for i in range(n):
        m = today.month - i
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        months.append(f"{y}-{m:02d}")
    return months

def get_current_balance(user):
    conn = get_conn()
    row = conn.execute(
        "SELECT balance FROM user_balance WHERE username=?", (user,)
    ).fetchone()
    conn.close()
    return row[0] if row else 0.0

def set_current_balance(user, amount):
    conn = get_conn()
    conn.execute(
        "INSERT INTO user_balance (username, balance) VALUES (?,?) "
        "ON CONFLICT(username) DO UPDATE SET balance=excluded.balance",
        (user, amount)
    )
    conn.commit()
    conn.close()

def get_salary(month, user):
    conn = get_conn()
    row = conn.execute(
        "SELECT amount FROM salary WHERE month=? AND username=?", (month, user)
    ).fetchone()
    conn.close()
    return row[0] if row else 0.0

def set_salary(month, amount, user):
    conn = get_conn()
    conn.execute("DELETE FROM salary WHERE month=? AND username=?", (month, user))
    conn.execute(
        "INSERT INTO salary (username, month, amount) VALUES (?,?,?)", (user, month, amount)
    )
    conn.commit()
    conn.close()

def get_monthly_expenses(month, user):
    conn = get_conn()
    df = pd.read_sql(
        "SELECT * FROM monthly_expenses WHERE month=? AND username=?",
        conn, params=(month, user)
    )
    conn.close()
    return df

def add_monthly_expense(month, name, category, amount, is_fixed, user):
    conn = get_conn()
    conn.execute(
        "INSERT INTO monthly_expenses (username, month, name, category, amount, is_fixed) "
        "VALUES (?,?,?,?,?,?)",
        (user, month, name, category, amount, int(is_fixed)),
    )
    conn.commit()
    conn.close()

def delete_monthly_expense(exp_id, user):
    conn = get_conn()
    conn.execute(
        "DELETE FROM monthly_expenses WHERE id=? AND username=?", (exp_id, user)
    )
    conn.commit()
    conn.close()

def get_daily_expenses(user, month=None):
    conn = get_conn()
    if month:
        df = pd.read_sql(
            "SELECT * FROM daily_expenses WHERE strftime('%Y-%m', date)=? AND username=?",
            conn, params=(month, user)
        )
    else:
        df = pd.read_sql(
            "SELECT * FROM daily_expenses WHERE username=?", conn, params=(user,)
        )
    conn.close()
    return df

def add_daily_expense(exp_date, description, category, amount, user):
    conn = get_conn()
    conn.execute(
        "INSERT INTO daily_expenses (username, date, description, category, amount) "
        "VALUES (?,?,?,?,?)",
        (user, str(exp_date), description, category, amount),
    )
    conn.commit()
    conn.close()

def delete_daily_expense(exp_id, user):
    conn = get_conn()
    conn.execute(
        "DELETE FROM daily_expenses WHERE id=? AND username=?", (exp_id, user)
    )
    conn.commit()
    conn.close()

def get_goals(user):
    conn = get_conn()
    df = pd.read_sql(
        "SELECT * FROM savings_goals WHERE username=?", conn, params=(user,)
    )
    conn.close()
    return df

def add_goal(name, target, current, user):
    conn = get_conn()
    conn.execute(
        "INSERT INTO savings_goals (username, name, target_amount, current_amount, created_date) "
        "VALUES (?,?,?,?,?)",
        (user, name, target, current, str(date.today())),
    )
    conn.commit()
    conn.close()

def update_goal_amount(goal_id, new_amount, user):
    conn = get_conn()
    conn.execute(
        "UPDATE savings_goals SET current_amount=? WHERE id=? AND username=?",
        (new_amount, goal_id, user)
    )
    conn.commit()
    conn.close()

def delete_goal(goal_id, user):
    conn = get_conn()
    conn.execute(
        "DELETE FROM savings_goals WHERE id=? AND username=?", (goal_id, user)
    )
    conn.commit()
    conn.close()

def calc_monthly_savings(month, user):
    salary = get_salary(month, user)
    monthly_df = get_monthly_expenses(month, user)
    daily_df = get_daily_expenses(user, month)
    monthly_total = monthly_df["amount"].sum() if not monthly_df.empty else 0.0
    daily_total = daily_df["amount"].sum() if not daily_df.empty else 0.0
    return salary - monthly_total - daily_total

# ─────────────────────────────────────────────
# MAIN APP
# ─────────────────────────────────────────────
st.title("💶 Personal Finance Manager")
st.caption("Track your income, expenses, and savings goals — all in one place.")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Dashboard",
    "💰 Income & Monthly Expenses",
    "🧾 Daily Expenses",
    "🎯 Savings Goals",
    "📈 History & Analytics",
])

# ─────────────────────────────────────────────
# TAB 1 — DASHBOARD
# ─────────────────────────────────────────────
with tab1:
    st.header("Monthly Snapshot")
    months = month_options()
    sel_month = st.selectbox("Select Month", months, key="dash_month")

    salary        = get_salary(sel_month, username)
    monthly_df    = get_monthly_expenses(sel_month, username)
    daily_df      = get_daily_expenses(username, sel_month)
    cur_balance   = get_current_balance(username)
    monthly_total = monthly_df["amount"].sum() if not monthly_df.empty else 0.0
    daily_total   = daily_df["amount"].sum()   if not daily_df.empty   else 0.0
    total_expenses = monthly_total + daily_total
    balance        = salary - total_expenses
    savings_rate   = (balance / salary * 100) if salary > 0 else 0
    net_worth      = cur_balance + balance

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("💵 Salary",          f"€{salary:,.2f}")
    col2.metric("📤 Total Expenses",  f"€{total_expenses:,.2f}")
    col3.metric(
        "💾 Monthly Balance",
        f"€{balance:,.2f}",
        delta=f"{savings_rate:.1f}% savings rate",
        delta_color="normal" if balance >= 0 else "inverse",
    )
    col4.metric("🏦 Current Savings", f"€{cur_balance:,.2f}")
    col5.metric("💰 Total Net Worth", f"€{net_worth:,.2f}")

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Expenses by Category")
        all_exp = pd.concat([
            monthly_df[["category", "amount"]] if not monthly_df.empty
                else pd.DataFrame(columns=["category", "amount"]),
            daily_df[["category", "amount"]]   if not daily_df.empty
                else pd.DataFrame(columns=["category", "amount"]),
        ])
        if not all_exp.empty:
            cat_totals = all_exp.groupby("category")["amount"].sum().reset_index()
            fig = px.pie(
                cat_totals,
                names="category",
                values="amount",
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set3,
            )
            fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No expense data for this month yet.")

    with col_right:
        st.subheader("Income vs Expenses Breakdown")
        if salary > 0 or total_expenses > 0:
            bar_data = pd.DataFrame({
                "Type":   ["Salary", "Monthly Expenses", "Daily Expenses", "Balance"],
                "Amount": [salary, monthly_total, daily_total, max(balance, 0)],
            })
            fig2 = px.bar(
                bar_data, x="Type", y="Amount", color="Type",
                color_discrete_map={
                    "Salary":            "#2ecc71",
                    "Monthly Expenses":  "#e74c3c",
                    "Daily Expenses":    "#e67e22",
                    "Balance":           "#3498db",
                },
                text_auto=".2f",
            )
            fig2.update_layout(
                showlegend=False, height=350,
                margin=dict(t=10, b=10), yaxis_title="Amount (€)",
            )
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("Enter your salary and expenses to see the breakdown.")

# ─────────────────────────────────────────────
# TAB 2 — INCOME & MONTHLY EXPENSES
# ─────────────────────────────────────────────
with tab2:
    st.header("Income & Monthly Expenses")
    months2    = month_options()
    sel_month2 = st.selectbox("Select Month", months2, key="inc_month")

    # ── Current Balance ──────────────────────
    st.subheader("🏦 Current Balance (What You Already Have)")
    cur_balance2 = get_current_balance(username)
    new_balance  = st.number_input(
        "Current savings / money you already have (€)",
        min_value=0.0,
        value=float(cur_balance2),
        step=50.0,
        format="%.2f",
        help="Your starting point. Does NOT affect savings goal forecasting — goals use only future monthly savings."
    )
    if st.button("💾 Save Current Balance"):
        set_current_balance(username, new_balance)
        st.success(f"Current balance of €{new_balance:,.2f} saved.")
        st.rerun()

    st.divider()

    # ── Salary ───────────────────────────────
    st.subheader("💵 Monthly Salary")
    cur_salary = get_salary(sel_month2, username)
    new_salary = st.number_input(
        "Net Salary (€)", min_value=0.0,
        value=float(cur_salary), step=50.0, format="%.2f"
    )
    if st.button("💾 Save Salary"):
        set_salary(sel_month2, new_salary, username)
        st.success(f"Salary of €{new_salary:,.2f} saved for {sel_month2}.")
        st.rerun()

    st.divider()

    # ── Add Monthly Expense ───────────────────
    st.subheader("➕ Add Monthly Expense")
    with st.form("add_monthly_exp"):
        col_a, col_b = st.columns(2)
        with col_a:
            exp_name      = st.text_input("Expense Name", placeholder="e.g. Rent, Electricity…")
            suggested_cat = FIXED_EXPENSE_SUGGESTIONS.get(exp_name, CATEGORIES[0])
            exp_category  = st.selectbox(
                "Category", CATEGORIES,
                index=CATEGORIES.index(suggested_cat) if suggested_cat in CATEGORIES else 0,
            )
        with col_b:
            exp_amount = st.number_input("Amount (€)", min_value=0.01, step=1.0, format="%.2f")
            exp_fixed  = st.radio(
                "Type",
                ["Fixed (same every month)", "Variable (changes each month)"],
                horizontal=True,
            )
        submitted_main = st.form_submit_button(
            "✅ Add Expense", use_container_width=True, type="primary"
        )

    if submitted_main and exp_name and exp_amount > 0:
        add_monthly_expense(
            sel_month2, exp_name, exp_category, exp_amount,
            is_fixed=(exp_fixed == "Fixed (same every month)"),
            user=username,
        )
        st.success(f"Added: {exp_name} — €{exp_amount:.2f} [{exp_category}]")
        st.rerun()

    # ── Monthly Expenses Table ────────────────
    st.subheader(f"📋 Expenses for {sel_month2}")
    me_df = get_monthly_expenses(sel_month2, username)
    if not me_df.empty:
        me_df["Type"]    = me_df["is_fixed"].apply(lambda x: "🔒 Fixed" if x else "🔄 Variable")
        display_df       = me_df[["id", "name", "category", "amount", "Type"]].copy()
        display_df.columns = ["ID", "Name", "Category", "Amount (€)", "Type"]
        st.dataframe(display_df.set_index("ID"), use_container_width=True)

        fixed_total    = me_df[me_df["is_fixed"] == 1]["amount"].sum()
        variable_total = me_df[me_df["is_fixed"] == 0]["amount"].sum()
        c1, c2, c3     = st.columns(3)
        c1.metric("🔒 Fixed Total",    f"€{fixed_total:,.2f}")
        c2.metric("🔄 Variable Total", f"€{variable_total:,.2f}")
        c3.metric("📊 Grand Total",    f"€{(fixed_total + variable_total):,.2f}")

        del_id = st.number_input("Delete expense by ID", min_value=0, step=1, value=0)
        if st.button("🗑️ Delete Selected Expense") and del_id > 0:
            delete_monthly_expense(del_id, username)
            st.success(f"Expense #{del_id} deleted.")
            st.rerun()
    else:
        st.info("No monthly expenses added yet for this month.")

# ─────────────────────────────────────────────
# TAB 3 — DAILY EXPENSES
# ─────────────────────────────────────────────
with tab3:
    st.header("🧾 Daily Expenses")

    with st.form("add_daily"):
        col1, col2 = st.columns(2)
        with col1:
            d_date = st.date_input("Date", value=date.today())
            d_desc = st.text_input("Description", placeholder="e.g. Coffee, Bus ticket, Lunch…")
        with col2:
            d_cat    = st.selectbox("Category", CATEGORIES)
            d_amount = st.number_input("Amount (€)", min_value=0.01, step=0.5, format="%.2f")
        if st.form_submit_button("✅ Add Daily Expense", type="primary", use_container_width=True):
            if d_desc and d_amount > 0:
                add_daily_expense(d_date, d_desc, d_cat, d_amount, username)
                st.success(f"Added: {d_desc} — €{d_amount:.2f}")
                st.rerun()

    st.divider()
    st.subheader("📋 Daily Expenses Log")

    months3      = month_options()
    filter_month = st.selectbox("Filter by Month", ["All"] + months3, key="daily_month_filter")
    daily_df     = get_daily_expenses(username, filter_month if filter_month != "All" else None)

    if not daily_df.empty:
        daily_df["date"]    = pd.to_datetime(daily_df["date"])
        daily_df_display    = daily_df[["id", "date", "description", "category", "amount"]].copy()
        daily_df_display.columns = ["ID", "Date", "Description", "Category", "Amount (€)"]
        daily_df_display    = daily_df_display.sort_values("Date", ascending=False)
        st.dataframe(daily_df_display.set_index("ID"), use_container_width=True)

        total_daily = daily_df["amount"].sum()
        avg_daily   = daily_df.groupby(daily_df["date"].dt.date)["amount"].sum().mean()
        c1, c2      = st.columns(2)
        c1.metric("💸 Total",    f"€{total_daily:,.2f}")
        c2.metric("📅 Avg/Day", f"€{avg_daily:,.2f}")

        daily_trend         = daily_df.groupby(daily_df["date"].dt.date)["amount"].sum().reset_index()
        daily_trend.columns = ["Date", "Amount"]
        fig = px.bar(
            daily_trend, x="Date", y="Amount",
            title="Daily Spending Trend",
            color_discrete_sequence=["#e67e22"]
        )
        fig.update_layout(height=300, margin=dict(t=40, b=10))
        st.plotly_chart(fig, use_container_width=True)

        del_id2 = st.number_input(
            "Delete daily expense by ID", min_value=0, step=1, value=0, key="del_daily"
        )
        if st.button("🗑️ Delete Daily Expense") and del_id2 > 0:
            delete_daily_expense(del_id2, username)
            st.success(f"Expense #{del_id2} deleted.")
            st.rerun()
    else:
        st.info("No daily expenses recorded yet.")

# ─────────────────────────────────────────────
# TAB 4 — SAVINGS GOALS
# ─────────────────────────────────────────────
with tab4:
    st.header("🎯 Savings Goals & Forecasting")
    st.markdown(
        "Define a savings target. The forecast is based **only on your future monthly savings** "
        "— your existing balance is excluded from the calculation."
    )

    # Average monthly savings from months that have salary data
    all_months           = month_options(6)
    monthly_savings_list = [
        (m, calc_monthly_savings(m, username))
        for m in all_months if get_salary(m, username) > 0
    ]
    avg_monthly_saving = (
        sum(s for _, s in monthly_savings_list) / len(monthly_savings_list)
        if monthly_savings_list else 0.0
    )

    if avg_monthly_saving > 0:
        st.info(
            f"📈 Average monthly savings (from months with salary data): "
            f"**€{avg_monthly_saving:,.2f}/month**"
        )
    else:
        st.warning(
            "⚠️ No salary data found yet. "
            "Please enter your salary in the 'Income & Monthly Expenses' tab first."
        )

    st.divider()

    # ── Add Goal ─────────────────────────────
    with st.form("add_goal_form"):
        st.subheader("➕ New Savings Goal")
        col1, col2, col3 = st.columns(3)
        with col1:
            g_name = st.text_input(
                "Goal Name", placeholder="e.g. Vacation, Laptop, Emergency Fund"
            )
        with col2:
            g_target = st.number_input(
                "Target Amount (€)", min_value=1.0, step=100.0, format="%.2f"
            )
        with col3:
            g_current = st.number_input(
                "Already Saved for This Goal (€)",
                min_value=0.0, step=10.0, format="%.2f",
                help="How much you've already set aside specifically for this goal."
            )
        if st.form_submit_button("✅ Add Goal", type="primary", use_container_width=True):
            if g_name and g_target > 0:
                add_goal(g_name, g_target, g_current, username)
                st.success(f"Goal '{g_name}' added!")
                st.rerun()

    # ── Goals List ───────────────────────────
    goals_df = get_goals(username)
    if not goals_df.empty:
        st.subheader("📋 Your Goals")
        for _, row in goals_df.iterrows():
            remaining = row["target_amount"] - row["current_amount"]
            progress  = min(row["current_amount"] / row["target_amount"], 1.0)

            if avg_monthly_saving > 0 and remaining > 0:
                months_needed = remaining / avg_monthly_saving
                months_int    = int(months_needed) + (1 if months_needed % 1 > 0 else 0)
                reach_date    = date.today().replace(day=1)
                for _ in range(months_int):
                    if reach_date.month == 12:
                        reach_date = reach_date.replace(year=reach_date.year + 1, month=1)
                    else:
                        reach_date = reach_date.replace(month=reach_date.month + 1)
                forecast_text = (
                    f"⏳ ~{months_int} months to go · "
                    f"Est. completion: **{reach_date.strftime('%B %Y')}** "
                    f"*(saving ~€{avg_monthly_saving:,.2f}/month from future income)*"
                )
            elif remaining <= 0:
                forecast_text = "✅ Goal reached!"
            else:
                forecast_text = "⚠️ Add salary data to get a forecast."

            with st.expander(
                f"🎯 {row['name']} — "
                f"€{row['current_amount']:,.0f} / €{row['target_amount']:,.0f}",
                expanded=True
            ):
                st.progress(progress, text=f"{progress * 100:.1f}% complete")
                st.markdown(forecast_text)

                # Projection chart — starts from goal's current_amount,
                # grows by avg_monthly_saving each month (future income only)
                if avg_monthly_saving > 0 and remaining > 0:
                    months_to_show       = min(months_int + 1, 36)
                    proj_months, proj_amounts = [], []
                    cur   = row["current_amount"]
                    today = date.today()
                    for i in range(months_to_show + 1):
                        m = today.month + i
                        y = today.year + (m - 1) // 12
                        m = (m - 1) % 12 + 1
                        proj_months.append(f"{y}-{m:02d}")
                        proj_amounts.append(
                            min(cur + avg_monthly_saving * i, row["target_amount"])
                        )

                    fig_g = go.Figure()
                    fig_g.add_trace(go.Scatter(
                        x=proj_months, y=proj_amounts,
                        mode="lines+markers",
                        name="Projected Savings",
                        line=dict(color="#2ecc71", width=2),
                        fill="tozeroy",
                        fillcolor="rgba(46,204,113,0.15)",
                    ))
                    fig_g.add_hline(
                        y=row["target_amount"],
                        line_dash="dash",
                        line_color="#e74c3c",
                        annotation_text=f"Target: €{row['target_amount']:,.0f}",
                    )
                    fig_g.update_layout(
                        height=280,
                        margin=dict(t=10, b=10, l=10, r=10),
                        yaxis_title="Saved for Goal (€)",
                        xaxis_title="Month",
                    )
                    st.plotly_chart(fig_g, use_container_width=True)

                new_saved    = st.number_input(
                    f"Update saved amount for '{row['name']}'",
                    min_value=0.0,
                    value=float(row["current_amount"]),
                    step=10.0,
                    key=f"upd_{row['id']}",
                )
                col_upd, col_del = st.columns(2)
                with col_upd:
                    if st.button("💾 Update", key=f"save_{row['id']}", use_container_width=True):
                        update_goal_amount(row["id"], new_saved, username)
                        st.rerun()
                with col_del:
                    if st.button("🗑️ Delete Goal", key=f"del_{row['id']}", use_container_width=True):
                        delete_goal(row["id"], username)
                        st.rerun()
    else:
        st.info("No savings goals yet. Add one above!")

# ─────────────────────────────────────────────
# TAB 5 — HISTORY & ANALYTICS
# ─────────────────────────────────────────────
with tab5:
    st.header("📈 Multi-Month Analytics")

    n_months    = st.slider("How many months to analyze?", 2, 12, 6)
    hist_months = month_options(n_months)

    rows = []
    for m in reversed(hist_months):
        sal = get_salary(m, username)
        me  = get_monthly_expenses(m, username)
        de  = get_daily_expenses(username, m)
        mt  = me["amount"].sum() if not me.empty else 0.0
        dt  = de["amount"].sum() if not de.empty else 0.0
        rows.append({
            "Month":        m,
            "Salary":       sal,
            "Monthly Exp.": mt,
            "Daily Exp.":   dt,
            "Balance":      sal - mt - dt,
        })

    hist_df          = pd.DataFrame(rows)
    hist_df_filtered = hist_df[hist_df["Salary"] > 0]

    if not hist_df_filtered.empty:
        fig_hist = go.Figure()
        fig_hist.add_trace(go.Bar(
            x=hist_df_filtered["Month"],
            y=hist_df_filtered["Salary"],
            name="Salary", marker_color="#2ecc71"
        ))
        fig_hist.add_trace(go.Bar(
            x=hist_df_filtered["Month"],
            y=hist_df_filtered["Monthly Exp."] + hist_df_filtered["Daily Exp."],
            name="Total Expenses", marker_color="#e74c3c"
        ))
        fig_hist.add_trace(go.Scatter(
            x=hist_df_filtered["Month"],
            y=hist_df_filtered["Balance"],
            name="Balance", mode="lines+markers",
            line=dict(color="#3498db", width=3)
        ))
        fig_hist.update_layout(
            barmode="group", height=400,
            margin=dict(t=20, b=20),
            yaxis_title="Amount (€)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        st.plotly_chart(fig_hist, use_container_width=True)

        st.subheader("Summary Table")
        st.dataframe(
            hist_df_filtered.set_index("Month").style.format("€{:.2f}"),
            use_container_width=True
        )

        avg_sal = hist_df_filtered["Salary"].mean()
        avg_exp = (hist_df_filtered["Monthly Exp."] + hist_df_filtered["Daily Exp."]).mean()
        avg_bal = hist_df_filtered["Balance"].mean()
        c1, c2, c3 = st.columns(3)
        c1.metric("📊 Avg Monthly Salary",   f"€{avg_sal:,.2f}")
        c2.metric("📊 Avg Monthly Expenses", f"€{avg_exp:,.2f}")
        c3.metric("📊 Avg Monthly Balance",  f"€{avg_bal:,.2f}")
    else:
        st.info("Enter salary data for at least one month to see analytics.")
