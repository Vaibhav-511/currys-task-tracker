import hashlib
import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

# --- 1. PAGE SETUP ---
st.set_page_config(page_title="Currys Task Tracker", page_icon="✅", layout="centered")
st.title("Currys Shift Task Tracker")

# --- 2. SECURITY HELPER (SCRAMBLES PASSWORDS) ---
def make_secret_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

# Priority display badges & sorting order
PRIORITY_BADGE = {
    "High": "🔴 High",
    "Medium": "🟡 Medium",
    "Low": "🟢 Low"
}
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}

# --- 3. CONNECT TO GOOGLE SHEETS ---
conn = st.connection("gsheets", type=GSheetsConnection)

def load_users() -> pd.DataFrame:
    df = conn.read(worksheet="users", ttl=0)
    if df.empty or "name" not in df.columns:
        return pd.DataFrame(columns=["name", "password_hash"])
    return df.dropna(how="all")

def save_users(df: pd.DataFrame):
    conn.update(worksheet="users", data=df)

def load_tasks() -> pd.DataFrame:
    df = conn.read(worksheet="tasks", ttl=0)
    if df.empty or "id" not in df.columns:
        return pd.DataFrame(columns=["id", "employee_name", "task_text", "priority", "is_done"])
    df = df.dropna(how="all")
    df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
    df["is_done"] = pd.to_numeric(df["is_done"], errors="coerce").fillna(0).astype(int)
    df["priority"] = df["priority"].fillna("Medium").astype(str)
    return df

def save_tasks(df: pd.DataFrame):
    conn.update(worksheet="tasks", data=df)

# --- 4. SIDEBAR MENU ---
mode = st.sidebar.radio("Choose Mode:", ["Employee Login", "Admin Dashboard (Manager)"])

# ==========================================
# MODE A: EMPLOYEE VIEW (Password Protected)
# ==========================================
if mode == "Employee Login":
    users_df = load_users()

    if users_df.empty:
        st.info("No employees added yet! Ask the manager to add users in the Admin Dashboard.")
    else:
        st.subheader("Employee Login")
        user_names = sorted(users_df["name"].astype(str).tolist())
        selected_user = st.selectbox("Select your name:", user_names)
        entered_password = st.text_input("Enter your password:", type="password")

        if entered_password:
            user_row = users_df[users_df["name"] == selected_user]
            stored_hash = str(user_row.iloc[0]["password_hash"])

            if stored_hash == make_secret_password(entered_password):
                st.success(f"Welcome, {selected_user}! Here are your tasks:")

                tasks_df = load_tasks()
                my_tasks = tasks_df[tasks_df["employee_name"] == selected_user].copy()

                if my_tasks.empty:
                    st.write("No tasks assigned to you right now. Enjoy your shift!")
                else:
                    # Sort so High priority shows at the top
                    my_tasks["sort_key"] = my_tasks["priority"].map(lambda p: PRIORITY_ORDER.get(p, 1))
                    my_tasks = my_tasks.sort_values(by=["is_done", "sort_key", "id"])

                    # Progress Bar
                    total = len(my_tasks)
                    done = int(my_tasks["is_done"].sum())
                    pct = int((done / total) * 100)

                    st.write(f"**Your Progress: {done} of {total} completed ({pct}%)**")
                    st.progress(pct / 100.0)
                    st.divider()

                    # Checkboxes
                    for _, row in my_tasks.iterrows():
                        task_id = int(row["id"])
                        badge = PRIORITY_BADGE.get(row["priority"], "🟡 Medium")
                        label = f"{badge}  |  {row['task_text']}"
                        is_done = bool(row["is_done"])

                        checked = st.checkbox(label, value=is_done, key=f"task_{task_id}")
                        if checked != is_done:
                            tasks_df.loc[tasks_df["id"] == task_id, "is_done"] = 1 if checked else 0
                            save_tasks(tasks_df)
                            st.rerun()
            else:
                st.error("Wrong password! Please try again.")

# ==========================================
# MODE B: ADMIN DASHBOARD (For You)
# ==========================================
elif mode == "Admin Dashboard (Manager)":
    admin_pass = st.text_input("Enter Admin Password:", type="password")

    # Change "currys123" to your own secret password!
    if admin_pass == "currys123":
        tab1, tab2, tab3 = st.tabs(["📊 All Progress", "➕ Assign / Delete Tasks", "👤 Manage Employees"])

        # --- TAB 1: TEAM PROGRESS + DAILY RESET ---
        with tab1:
            st.subheader("Team Progress Overview")
            users_df = load_users()
            tasks_df = load_tasks()

            # Daily Reset Button
            if st.button("🔄 Daily Reset (Uncheck ALL Tasks)", type="primary"):
                if not tasks_df.empty:
                    tasks_df["is_done"] = 0
                    save_tasks(tasks_df)
                    st.success("All tasks have been reset for the new shift!")
                    st.rerun()
                else:
                    st.info("No tasks to reset.")

            st.divider()

            if users_df.empty:
                st.write("No employees added yet.")
            else:
                for user in sorted(users_df["name"].astype(str).tolist()):
                    u_tasks = tasks_df[tasks_df["employee_name"] == user]
                    total = len(u_tasks)
                    done = int(u_tasks["is_done"].sum()) if total > 0 else 0
                    pct = int((done / total) * 100) if total > 0 else 0

                    st.write(f"**{user}** — {done}/{total} tasks done (**{pct}%**)")
                    st.progress(pct / 100.0)

        # --- TAB 2: ASSIGN & DELETE TASKS ---
        with tab2:
            st.subheader("Assign a New Task")
            users_df = load_users()
            tasks_df = load_tasks()

            if users_df.empty:
                st.warning("Add an employee in the 'Manage Employees' tab first!")
            else:
                user_names = sorted(users_df["name"].astype(str).tolist())
                col1, col2 = st.columns([2, 1])
                with col1:
                    target_user = st.selectbox("Assign to:", user_names)
                with col2:
                    priority = st.selectbox("Priority:", ["High", "Medium", "Low"])

                new_task = st.text_input("Task description (e.g., Restock laptop bay):")

                if st.button("Add Task"):
                    if new_task.strip():
                        next_id = int(tasks_df["id"].max()) + 1 if not tasks_df.empty else 1
                        new_row = pd.DataFrame([{
                            "id": next_id,
                            "employee_name": target_user,
                            "task_text": new_task.strip(),
                            "priority": priority,
                            "is_done": 0
                        }])
                        updated_tasks = pd.concat([tasks_df, new_row], ignore_index=True)
                        save_tasks(updated_tasks)
                        st.success(f"Added {priority} priority task for {target_user}!")
                        st.rerun()
                    else:
                        st.warning("Please type a task first.")

                # Delete Task Section
                st.divider()
                st.subheader("Manage / Delete Existing Tasks")
                if tasks_df.empty:
                    st.info("No tasks in the list yet.")
                else:
                    for _, row in tasks_df.sort_values(by=["employee_name", "id"]).iterrows():
                        c1, c2 = st.columns([4, 1])
                        status = "✅" if row["is_done"] == 1 else "⬜"
                        badge = PRIORITY_BADGE.get(row["priority"], "🟡 Medium")
                        c1.write(f"{status} **{row['employee_name']}** ({badge}): {row['task_text']}")
                        if c2.button("🗑️ Delete", key=f"del_{int(row['id'])}"):
                            tasks_df = tasks_df[tasks_df["id"] != int(row["id"])]
                            save_tasks(tasks_df)
                            st.success("Task deleted!")
                            st.rerun()

        # --- TAB 3: ADD EMPLOYEES ---
        with tab3:
            st.subheader("Add New Employee")
            users_df = load_users()
            new_name = st.text_input("Employee Name:")
            new_pass = st.text_input("Set Employee Password:", type="password")

            if st.button("Create User"):
                if new_name.strip() and new_pass.strip():
                    if new_name.strip() in users_df["name"].astype(str).tolist():
                        st.error("That name already exists!")
                    else:
                        new_row = pd.DataFrame([{
                            "name": new_name.strip(),
                            "password_hash": make_secret_password(new_pass.strip())
                        }])
                        updated_users = pd.concat([users_df, new_row], ignore_index=True)
                        save_users(updated_users)
                        st.success(f"Added {new_name.strip()}!")
                        st.rerun()
                else:
                    st.warning("Please enter both a name and a password.")

    elif admin_pass:
        st.error("Wrong Admin Password!")
