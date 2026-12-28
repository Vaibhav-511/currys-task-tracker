import hashlib
import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

# --- 1. PAGE CONFIG ---
st.set_page_config(
    page_title="Currys Task Tracker",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# --- 2. CUSTOM CSS (MODERN MOBILE-FRIENDLY LOOK) ---
st.markdown("""
    <style>
    /* Clean page background & font tweaks */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 720px;
    }

    /* Currys-inspired Hero Banner */
    .hero-banner {
        background: linear-gradient(135deg, #4b2882 0%, #6d28d9 60%, #2563eb 100%);
        padding: 1.5rem 1.75rem;
        border-radius: 16px;
        color: white;
        margin-bottom: 1.25rem;
        box-shadow: 0 6px 20px rgba(75, 40, 130, 0.25);
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 800;
        letter-spacing: -0.3px;
        color: #ffffff;
    }
    .hero-banner p {
        margin: 0.35rem 0 0 0;
        font-size: 0.95rem;
        opacity: 0.9;
        color: #e9d5ff;
    }

    /* KPI Metric Cards */
    .metric-card {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 0.9rem 1rem;
        text-align: center;
        box-shadow: 0 2px 6px rgba(0,0,0,0.04);
    }
    .metric-val {
        font-size: 1.6rem;
        font-weight: 800;
        color: #4b2882;
        line-height: 1.2;
    }
    .metric-label {
        font-size: 0.78rem;
        color: #6b7280;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        font-weight: 600;
        margin-top: 0.2rem;
    }

    /* Employee Progress Card (Admin View) */
    .emp-card {
        background: #f9fafb;
        border: 1px solid #e5e7eb;
        border-left: 5px solid #6d28d9;
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.5rem;
    }
    .emp-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-weight: 700;
        font-size: 1rem;
        color: #1f2937;
    }
    .emp-pct {
        background: #ede9fe;
        color: #5b21b6;
        padding: 0.15rem 0.6rem;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 700;
    }

    /* Priority Pills */
    .pill {
        display: inline-block;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
    }
    .pill-high { background: #fee2e2; color: #b91c1c; }
    .pill-medium { background: #fef3c7; color: #b45309; }
    .pill-low { background: #dcfce7; color: #15803d; }

    /* Thicker, smoother progress bar */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #6d28d9, #2563eb);
        border-radius: 999px;
        height: 12px;
    }
    .stProgress > div > div > div {
        background-color: #e5e7eb;
        border-radius: 999px;
        height: 12px;
    }

    /* Full-width rounded buttons for easy thumb tapping */
    div.stButton > button {
        border-radius: 10px;
        font-weight: 600;
        transition: all 0.2s ease;
    }
    </style>
""", unsafe_allow_html=True)

# --- 3. HERO HEADER ---
st.markdown("""
    <div class="hero-banner">
        <h1>⚡ Currys Shift Task Tracker</h1>
        <p>Live shift checklist • Real-time progress • Mobile ready</p>
    </div>
""", unsafe_allow_html=True)

# --- 4. HELPERS & CACHED GOOGLE SHEETS ---
def make_secret_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

PRIORITY_BADGE = {"High": "🔴 High", "Medium": "🟡 Medium", "Low": "🟢 Low"}
PRIORITY_PILL = {
    "High": '<span class="pill pill-high">HIGH</span>',
    "Medium": '<span class="pill pill-medium">MEDIUM</span>',
    "Low": '<span class="pill pill-low">LOW</span>',
}
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}

conn = st.connection("gsheets", type=GSheetsConnection)

def _read_users_from_sheet() -> pd.DataFrame:
    df = conn.read(worksheet="users", ttl=60)
    if df is None or df.empty or "name" not in df.columns:
        return pd.DataFrame(columns=["name", "password_hash"])
    return df.dropna(how="all").copy()

def _read_tasks_from_sheet() -> pd.DataFrame:
    df = conn.read(worksheet="tasks", ttl=60)
    if df is None or df.empty or "id" not in df.columns:
        return pd.DataFrame(columns=["id", "employee_name", "task_text", "priority", "is_done"])
    df = df.dropna(how="all").copy()
    df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
    df["is_done"] = pd.to_numeric(df["is_done"], errors="coerce").fillna(0).astype(int)
    df["priority"] = df["priority"].fillna("Medium").astype(str)
    return df

def get_data(force_refresh: bool = False):
    if force_refresh or "users_df" not in st.session_state:
        st.session_state.users_df = _read_users_from_sheet()
    if force_refresh or "tasks_df" not in st.session_state:
        st.session_state.tasks_df = _read_tasks_from_sheet()
    return st.session_state.users_df, st.session_state.tasks_df

def save_users(df: pd.DataFrame):
    conn.update(worksheet="users", data=df)
    conn.clear()
    st.session_state.users_df = df.copy()

def save_tasks(df: pd.DataFrame):
    conn.update(worksheet="tasks", data=df)
    conn.clear()
    st.session_state.tasks_df = df.copy()

# --- 5. TOP NAVIGATION (BETTER ON PHONES THAN SIDEBAR) ---
nav_col, ref_col = st.columns([4, 1])
with nav_col:
    mode = st.segmented_control(
        "Mode",
        ["Employee Login", "Admin Dashboard"],
        default="Employee Login",
        label_visibility="collapsed"
    )
with ref_col:
    if st.button("🔄 Refresh", use_container_width=True):
        conn.clear()
        get_data(force_refresh=True)
        st.rerun()

users_df, tasks_df = get_data(force_refresh=False)

# ==========================================
# MODE A: EMPLOYEE LOGIN
# ==========================================
if mode == "Employee Login":
    if users_df.empty:
        st.info("No employees added yet. Ask your manager to add users in the Admin Dashboard.")
    else:
        with st.container(border=True):
            st.markdown("#### 👤 Sign in to your shift")
            user_names = sorted(users_df["name"].astype(str).tolist())
            c1, c2 = st.columns(2)
            selected_user = c1.selectbox("Select your name", user_names)
            entered_password = c2.text_input("Password", type="password", placeholder="Enter PIN / password")

        if entered_password:
            user_row = users_df[users_df["name"] == selected_user]
            stored_hash = str(user_row.iloc[0]["password_hash"])

            if stored_hash == make_secret_password(entered_password):
                my_tasks = tasks_df[tasks_df["employee_name"] == selected_user].copy()

                if my_tasks.empty:
                    st.success(f"Welcome, **{selected_user}**! No tasks assigned to you right now.")
                else:
                    total = len(my_tasks)
                    done = int(my_tasks["is_done"].sum())
                    remaining = total - done
                    pct = int((done / total) * 100)

                    # Metric Cards Row
                    m1, m2, m3 = st.columns(3)
                    m1.markdown(f'<div class="metric-card"><div class="metric-val">{total}</div><div class="metric-label">Total</div></div>', unsafe_allow_html=True)
                    m2.markdown(f'<div class="metric-card"><div class="metric-val" style="color:#15803d;">{done}</div><div class="metric-label">Done</div></div>', unsafe_allow_html=True)
                    m3.markdown(f'<div class="metric-card"><div class="metric-val" style="color:#b45309;">{remaining}</div><div class="metric-label">Left</div></div>', unsafe_allow_html=True)

                    st.write("")
                    st.markdown(f"**{selected_user}'s Progress — {pct}% Complete**")
                    st.progress(pct / 100.0)
                    st.divider()

                    # Sort so unfinished + High Priority appear first
                    my_tasks["sort_key"] = my_tasks["priority"].map(lambda p: PRIORITY_ORDER.get(p, 1))
                    my_tasks = my_tasks.sort_values(by=["is_done", "sort_key", "id"])

                    changed = False
                    updated_tasks = tasks_df.copy()

                    for _, row in my_tasks.iterrows():
                        task_id = int(row["id"])
                        is_done = bool(row["is_done"])
                        badge = PRIORITY_BADGE.get(row["priority"], "🟡 Medium")

                        with st.container(border=True):
                            label = f"~~{row['task_text']}~~" if is_done else f"**{row['task_text']}**"
                            checked = st.checkbox(
                                f"{badge}  •  {label}",
                                value=is_done,
                                key=f"task_{task_id}"
                            )
                            if checked != is_done:
                                updated_tasks.loc[updated_tasks["id"] == task_id, "is_done"] = 1 if checked else 0
                                changed = True

                    if changed:
                        save_tasks(updated_tasks)
                        st.rerun()

                    if pct == 100:
                        st.balloons()
                        st.success("All shift tasks completed! Great job.")
            else:
                st.error("Wrong password! Please try again.")

# ==========================================
# MODE B: ADMIN DASHBOARD
# ==========================================
elif mode == "Admin Dashboard":
    admin_pass = st.text_input("Enter Admin Password", type="password", placeholder="Manager password")

    if admin_pass == "currys123":
        # Top store-wide summary cards
        total_all = len(tasks_df)
        done_all = int(tasks_df["is_done"].sum()) if total_all > 0 else 0
        pct_all = int((done_all / total_all) * 100) if total_all > 0 else 0

        a1, a2, a3 = st.columns(3)
        a1.markdown(f'<div class="metric-card"><div class="metric-val">{len(users_df)}</div><div class="metric-label">Staff</div></div>', unsafe_allow_html=True)
        a2.markdown(f'<div class="metric-card"><div class="metric-val">{done_all}/{total_all}</div><div class="metric-label">Tasks Done</div></div>', unsafe_allow_html=True)
        a3.markdown(f'<div class="metric-card"><div class="metric-val" style="color:#2563eb;">{pct_all}%</div><div class="metric-label">Team Rate</div></div>', unsafe_allow_html=True)

        st.write("")
        tab1, tab2, tab3 = st.tabs(["📊 Team Progress", "➕ Assign / Delete", "👤 Employees"])

        # TAB 1: TEAM PROGRESS
        with tab1:
            if st.button("🔄 Daily Reset (Uncheck ALL Tasks)", type="primary", use_container_width=True):
                if not tasks_df.empty:
                    reset_df = tasks_df.copy()
                    reset_df["is_done"] = 0
                    save_tasks(reset_df)
                    st.success("All tasks reset for the new shift!")
                    st.rerun()

            st.write("")
            if users_df.empty:
                st.info("No employees added yet.")
            else:
                for user in sorted(users_df["name"].astype(str).tolist()):
                    u_tasks = tasks_df[tasks_df["employee_name"] == user]
                    total = len(u_tasks)
                    done = int(u_tasks["is_done"].sum()) if total > 0 else 0
                    pct = int((done / total) * 100) if total > 0 else 0

                    st.markdown(f"""
                        <div class="emp-card">
                            <div class="emp-header">
                                <span>{user}</span>
                                <span class="emp-pct">{done}/{total} • {pct}%</span>
                            </div>
                        </div>
                    """, unsafe_allow_html=True)
                    st.progress(pct / 100.0)

        # TAB 2: ASSIGN & DELETE TASKS
        with tab2:
            if users_df.empty:
                st.warning("Add an employee in the **Employees** tab first!")
            else:
                with st.container(border=True):
                    st.markdown("#### ➕ Assign a New Task")
                    user_names = sorted(users_df["name"].astype(str).tolist())
                    c1, c2 = st.columns([2, 1])
                    target_user = c1.selectbox("Assign to", user_names)
                    priority = c2.selectbox("Priority", ["High", "Medium", "Low"])
                    new_task = st.text_input("Task description", placeholder="e.g., Restock laptop bay, check price tickets")

                    if st.button("Add Task", type="primary", use_container_width=True) and new_task.strip():
                        next_id = int(tasks_df["id"].max()) + 1 if not tasks_df.empty else 1
                        new_row = pd.DataFrame([{
                            "id": next_id,
                            "employee_name": target_user,
                            "task_text": new_task.strip(),
                            "priority": priority,
                            "is_done": 0,
                        }])
                        save_tasks(pd.concat([tasks_df, new_row], ignore_index=True))
                        st.success(f"Added **{priority}** priority task for **{target_user}**!")
                        st.rerun()

                st.write("")
                st.markdown("#### Existing Tasks")
                if tasks_df.empty:
                    st.info("No tasks yet.")
                else:
                    for _, row in tasks_df.sort_values(by=["employee_name", "id"]).iterrows():
                        with st.container(border=True):
                            c1, c2 = st.columns([5, 1])
                            status = "✅" if row["is_done"] == 1 else "⬜"
                            pill = PRIORITY_PILL.get(row["priority"], PRIORITY_PILL["Medium"])
                            c1.markdown(f"{status} **{row['employee_name']}** {pill}<br>{row['task_text']}", unsafe_allow_html=True)
                            if c2.button("🗑️", key=f"del_{int(row['id'])}", use_container_width=True):
                                filtered = tasks_df[tasks_df["id"] != int(row["id"])].copy()
                                save_tasks(filtered)
                                st.rerun()

        # TAB 3: ADD EMPLOYEES
        with tab3:
            with st.container(border=True):
                st.markdown("#### Add New Employee")
                new_name = st.text_input("Employee Name", placeholder="e.g., Sarah")
                new_pass = st.text_input("Set Employee Password", type="password", placeholder="Simple PIN or password")
                if st.button("Create User", type="primary", use_container_width=True):
                    if new_name.strip() and new_pass.strip():
                        if new_name.strip() in users_df["name"].astype(str).tolist():
                            st.error("That name already exists!")
                        else:
                            new_row = pd.DataFrame([{
                                "name": new_name.strip(),
                                "password_hash": make_secret_password(new_pass.strip()),
                            }])
                            save_users(pd.concat([users_df, new_row], ignore_index=True))
                            st.success(f"Added **{new_name.strip()}**!")
                            st.rerun()
                    else:
                        st.warning("Please enter both a name and a password.")

    elif admin_pass:
        st.error("Wrong Admin Password!")
