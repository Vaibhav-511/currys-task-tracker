import hashlib
import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

# --- 1. PAGE CONFIG ---
st.set_page_config(
    page_title="Currys Task Tracker",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# --- 2. CUSTOM CSS ---
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 740px;
    }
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
        color: #ffffff;
    }
    .hero-banner p {
        margin: 0.35rem 0 0 0;
        font-size: 0.95rem;
        color: #e9d5ff;
    }
    .metric-card {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 0.9rem 1rem;
        text-align: center;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04);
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
    div.stButton > button {
        border-radius: 10px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero-banner">
        <h1>⚡ Currys Shift Task Tracker</h1>
        <p>Live shift checklist • Persistent Google Sheets storage • Mobile ready</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 3. CONSTANTS & HELPERS ---
USER_COLS = ["name", "password_hash"]
TASK_COLS = ["id", "employee_name", "task_text", "priority", "is_done"]
PRIORITIES = ["High", "Medium", "Low"]
PRIORITY_BADGE = {"High": "🔴 High", "Medium": "🟡 Medium", "Low": "🟢 Low"}
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}

def make_secret_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def _get_spreadsheet():
    cfg = st.secrets["connections"]["gsheets"]
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(dict(cfg), scopes=scopes)
    client = gspread.authorize(creds)
    return client.open_by_url(cfg["spreadsheet"])

def _read_sheet_df(ws_name: str, cols: list[str]) -> pd.DataFrame:
    sh = _get_spreadsheet()
    ws = sh.worksheet(ws_name)
    values = ws.get_all_values()
    if not values:
        ws.update("A1", [cols])
        return pd.DataFrame(columns=cols)
    headers = [h.strip() for h in values[0]]
    rows = values[1:]
    if headers != cols:
        ws.update("A1", [cols])
    records = []
    for r in rows:
        padded = (r + [""] * len(cols))[: len(cols)]
        if any(cell.strip() for cell in padded):
            records.append(dict(zip(cols, padded)))
    return pd.DataFrame(records, columns=cols) if records else pd.DataFrame(columns=cols)

def _write_sheet_df(ws_name: str, cols: list[str], df: pd.DataFrame):
    sh = _get_spreadsheet()
    ws = sh.worksheet(ws_name)
    clean = df[cols].fillna("")
    payload = [cols] + [[str(v) for v in row] for row in clean.values.tolist()]
    ws.clear()
    ws.update("A1", payload)

def _read_users_from_sheet(fallback: pd.DataFrame | None = None) -> pd.DataFrame:
    df = _read_sheet_df("users", USER_COLS)
    if df.empty and fallback is not None and not fallback.empty:
        return fallback.copy()
    df["name"] = df["name"].astype(str).str.strip()
    df["password_hash"] = df["password_hash"].astype(str).str.strip()
    df = df[df["name"] != ""].drop_duplicates(subset=["name"], keep="last").reset_index(drop=True)
    return df

def _read_tasks_from_sheet(fallback: pd.DataFrame | None = None) -> pd.DataFrame:
    df = _read_sheet_df("tasks", TASK_COLS)
    if df.empty and fallback is not None and not fallback.empty:
        return fallback.copy()
    df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
    df["employee_name"] = df["employee_name"].astype(str).str.strip()
    df["task_text"] = df["task_text"].astype(str)
    df["priority"] = df["priority"].replace("", "Medium")
    df.loc[~df["priority"].isin(PRIORITIES), "priority"] = "Medium"
    df["is_done"] = pd.to_numeric(df["is_done"], errors="coerce").fillna(0).astype(int)
    return df[TASK_COLS].reset_index(drop=True)

def get_data(force_refresh: bool = False):
    prev_users = st.session_state.get("users_df")
    prev_tasks = st.session_state.get("tasks_df")
    if force_refresh or "users_df" not in st.session_state:
        st.session_state.users_df = _read_users_from_sheet(fallback=prev_users)
    if force_refresh or "tasks_df" not in st.session_state:
        st.session_state.tasks_df = _read_tasks_from_sheet(fallback=prev_tasks)
    return st.session_state.users_df, st.session_state.tasks_df

def save_users(df: pd.DataFrame):
    clean = df[USER_COLS].copy()
    _write_sheet_df("users", USER_COLS, clean)
    st.session_state.users_df = clean.reset_index(drop=True)

def save_tasks(df: pd.DataFrame):
    clean = df[TASK_COLS].copy()
    _write_sheet_df("tasks", TASK_COLS, clean)
    st.session_state.tasks_df = clean.reset_index(drop=True)

# --- 4. TOP NAVIGATION (READ-ONLY REFRESH) ---
nav_col, ref_col = st.columns([4, 1])
with nav_col:
    mode = st.segmented_control(
        "Mode",
        ["Employee Login", "Admin Dashboard"],
        default="Employee Login",
        label_visibility="collapsed",
    )
with ref_col:
    if st.button("🔄 Refresh", use_container_width=True, help="Reload users and tasks from Google Sheets"):
        get_data(force_refresh=True)
        st.toast("Refreshed from Google Sheets")
        st.rerun()

try:
    users_df, tasks_df = get_data(force_refresh=False)
except Exception as e:
    st.error(f"Could not connect to Google Sheets: {e}")
    users_df = st.session_state.get("users_df", pd.DataFrame(columns=USER_COLS))
    tasks_df = st.session_state.get("tasks_df", pd.DataFrame(columns=TASK_COLS))

# ==========================================
# MODE A: EMPLOYEE LOGIN
# ==========================================
if mode == "Employee Login":
    if users_df.empty:
        st.info("No employees added yet. Ask your manager to add users in the Admin Dashboard.")
    else:
        with st.container(border=True):
            st.markdown("#### 👤 Sign in to your shift")
            user_names = sorted(users_df["name"].tolist())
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

                    m1, m2, m3 = st.columns(3)
                    m1.markdown(f'<div class="metric-card"><div class="metric-val">{total}</div><div class="metric-label">Total</div></div>', unsafe_allow_html=True)
                    m2.markdown(f'<div class="metric-card"><div class="metric-val" style="color:#15803d;">{done}</div><div class="metric-label">Done</div></div>', unsafe_allow_html=True)
                    m3.markdown(f'<div class="metric-card"><div class="metric-val" style="color:#b45309;">{remaining}</div><div class="metric-label">Left</div></div>', unsafe_allow_html=True)

                    st.write("")
                    st.markdown(f"**{selected_user}'s Progress — {pct}% Complete**")
                    st.progress(pct / 100.0)
                    st.divider()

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
                            checked = st.checkbox(f"{badge}  •  {label}", value=is_done, key=f"task_{task_id}")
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
        total_all = len(tasks_df)
        done_all = int(tasks_df["is_done"].sum()) if total_all > 0 else 0
        pct_all = int((done_all / total_all) * 100) if total_all > 0 else 0

        a1, a2, a3 = st.columns(3)
        a1.markdown(f'<div class="metric-card"><div class="metric-val">{len(users_df)}</div><div class="metric-label">Staff</div></div>', unsafe_allow_html=True)
        a2.markdown(f'<div class="metric-card"><div class="metric-val">{done_all}/{total_all}</div><div class="metric-label">Tasks Done</div></div>', unsafe_allow_html=True)
        a3.markdown(f'<div class="metric-card"><div class="metric-val" style="color:#2563eb;">{pct_all}%</div><div class="metric-label">Team Rate</div></div>', unsafe_allow_html=True)

        st.write("")
        tab1, tab2, tab3 = st.tabs(["📊 Team Progress", "✏️ Assign / Edit / Delete", "👤 Employees"])

        # --- TAB 1: TEAM PROGRESS + COMPLETED-ONLY RESET ---
        with tab1:
            done_count = int(tasks_df["is_done"].sum()) if not tasks_df.empty else 0
            pending_count = len(tasks_df) - done_count

            if st.button(
                f"🧹 Clear Completed Tasks Only ({done_count} done, keep {pending_count} pending)",
                type="primary",
                use_container_width=True,
                disabled=(done_count == 0),
            ):
                remaining_tasks = tasks_df[tasks_df["is_done"] != 1].copy()
                save_tasks(remaining_tasks)
                st.success(f"Cleared {done_count} completed tasks. Kept {len(remaining_tasks)} pending tasks and all {len(users_df)} staff.")
                st.rerun()

            st.caption("Staff members are never deleted here. Only completed tasks are removed.")
            st.write("")

            if users_df.empty:
                st.info("No employees added yet.")
            else:
                for user in sorted(users_df["name"].tolist()):
                    u_tasks = tasks_df[tasks_df["employee_name"] == user]
                    total = len(u_tasks)
                    done = int(u_tasks["is_done"].sum()) if total > 0 else 0
                    pct = int((done / total) * 100) if total > 0 else 0

                    st.markdown(
                        f"""
                        <div class="emp-card">
                            <div class="emp-header">
                                <span>{user}</span>
                                <span class="emp-pct">{done}/{total} • {pct}%</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.progress(pct / 100.0)

        # --- TAB 2: ASSIGN, BATCH EDIT & BATCH DELETE ---
        with tab2:
            if users_df.empty:
                st.warning("Add an employee in the **Employees** tab first!")
            else:
                user_names = sorted(users_df["name"].tolist())

                with st.container(border=True):
                    st.markdown("#### ➕ Assign a New Task")
                    c1, c2 = st.columns([2, 1])
                    target_user = c1.selectbox("Assign to", user_names, key="new_task_user")
                    priority = c2.selectbox("Priority", PRIORITIES, index=1, key="new_task_prio")
                    new_task = st.text_input("Task description", placeholder="e.g., Restock laptop bay")

                    if st.button("Add Task", type="primary", use_container_width=True) and new_task.strip():
                        next_id = int(tasks_df["id"].max()) + 1 if not tasks_df.empty else 1
                        new_row = pd.DataFrame(
                            [
                                {
                                    "id": next_id,
                                    "employee_name": target_user,
                                    "task_text": new_task.strip(),
                                    "priority": priority,
                                    "is_done": 0,
                                }
                            ]
                        )
                        save_tasks(pd.concat([tasks_df, new_row], ignore_index=True))
                        st.success(f"Added **{priority}** task for **{target_user}**.")
                        st.rerun()

                st.write("")
                st.markdown("#### ✏️ Edit or Batch-Delete Tasks")

                if tasks_df.empty:
                    st.info("No tasks yet.")
                else:
                    filter_user = st.selectbox("Filter by employee", ["All"] + user_names, key="admin_filter_user")
                    view_df = tasks_df if filter_user == "All" else tasks_df[tasks_df["employee_name"] == filter_user]
                    view_df = view_df.sort_values(by=["employee_name", "id"])

                    with st.form("batch_task_editor"):
                        edited_rows = []
                        delete_ids = []

                        for _, row in view_df.iterrows():
                            tid = int(row["id"])
                            status_icon = "✅" if row["is_done"] == 1 else "⬜"
                            with st.container(border=True):
                                top_l, top_r = st.columns([5, 1])
                                top_l.markdown(f"{status_icon} **Task #{tid}**")
                                if top_r.checkbox("Del", key=f"del_chk_{tid}"):
                                    delete_ids.append(tid)

                                e1, e2, e3 = st.columns([2, 1, 3])
                                emp_idx = user_names.index(row["employee_name"]) if row["employee_name"] in user_names else 0
                                new_emp = e1.selectbox("Staff", user_names, index=emp_idx, key=f"emp_{tid}")
                                prio_idx = PRIORITIES.index(row["priority"]) if row["priority"] in PRIORITIES else 1
                                new_prio = e2.selectbox("Priority", PRIORITIES, index=prio_idx, key=f"prio_{tid}")
                                new_text = e3.text_input("Task text", value=row["task_text"], key=f"text_{tid}")

                                edited_rows.append(
                                    {
                                        "id": tid,
                                        "employee_name": new_emp,
                                        "task_text": new_text.strip() or row["task_text"],
                                        "priority": new_prio,
                                        "is_done": int(row["is_done"]),
                                    }
                                )

                        if st.form_submit_button("💾 Save All Edits & Deletions", type="primary", use_container_width=True):
                            edit_map = {r["id"]: r for r in edited_rows}
                            final_df = tasks_df.copy()
                            for tid, r in edit_map.items():
                                mask = final_df["id"] == tid
                                final_df.loc[mask, "employee_name"] = r["employee_name"]
                                final_df.loc[mask, "priority"] = r["priority"]
                                final_df.loc[mask, "task_text"] = r["task_text"]
                            if delete_ids:
                                final_df = final_df[~final_df["id"].isin(delete_ids)].copy()
                            save_tasks(final_df)
                            st.success(f"Saved edits and deleted {len(delete_ids)} task(s).")
                            st.rerun()

        # --- TAB 3: MANAGE EMPLOYEES (ADD, CHANGE PASSWORD, DELETE) ---
        with tab3:
            with st.container(border=True):
                st.markdown("#### Add New Employee")
                new_name = st.text_input("Employee Name", placeholder="e.g., Sarah")
                new_pass = st.text_input("Set Employee Password", type="password", placeholder="Simple PIN or password")
                if st.button("Create User", type="primary", use_container_width=True):
                    clean_name = new_name.strip()
                    if clean_name and new_pass.strip():
                        if clean_name in users_df["name"].tolist():
                            st.error("That name already exists!")
                        else:
                            new_row = pd.DataFrame([{"name": clean_name, "password_hash": make_secret_password(new_pass.strip())}])
                            save_users(pd.concat([users_df, new_row], ignore_index=True))
                            st.success(f"Added **{clean_name}**.")
                            st.rerun()
                    else:
                        st.warning("Please enter both a name and a password.")

            st.write("")
            if not users_df.empty:
                user_names = sorted(users_df["name"].tolist())

                with st.container(border=True):
                    st.markdown("#### 🔑 Change Staff Password")
                    pw_user = st.selectbox("Select employee", user_names, key="pw_user_select")
                    new_pw = st.text_input("New password / PIN", type="password", key="pw_new_input")
                    if st.button("Update Password", use_container_width=True):
                        if new_pw.strip():
                            updated_users = users_df.copy()
                            updated_users.loc[updated_users["name"] == pw_user, "password_hash"] = make_secret_password(new_pw.strip())
                            save_users(updated_users)
                            st.success(f"Password updated for **{pw_user}**.")
                            st.rerun()
                        else:
                            st.warning("Enter a new password first.")

                st.write("")
                with st.container(border=True):
                    st.markdown("#### 🗑️ Delete Staff Member")
                    del_user = st.selectbox("Select employee to remove", user_names, key="del_user_select")
                    confirm_del = st.checkbox(f"I want to permanently remove **{del_user}**", key="confirm_del_user")
                    if st.button("Delete Staff Member", type="secondary", use_container_width=True, disabled=not confirm_del):
                        remaining_users = users_df[users_df["name"] != del_user].copy()
                        save_users(remaining_users)
                        st.success(f"Removed **{del_user}** from staff list.")
                        st.rerun()

    elif admin_pass:
        st.error("Wrong Admin Password!")
