import sqlite3
import streamlit as st
import hashlib

# --- 1. SECURITY HELPER (SCRAMBLES PASSWORDS) ---
# Instead of saving "1234" as plain text, we turn it into a secret code.
def make_secret_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# --- 2. SETUP THE FILING CABINET (DATABASE) ---
def init_db():
    conn = sqlite3.connect("currys_tasks.db")
    c = conn.cursor()
    # Folder 1: Employees (id, name, scrambled password)
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    ''')
    # Folder 2: Tasks (id, employee_name, task_description, is_done)
    c.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_name TEXT NOT NULL,
            task_text TEXT NOT NULL,
            is_done INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

# Helper functions to talk to the database
def get_all_users():
    conn = sqlite3.connect("currys_tasks.db")
    c = conn.cursor()
    c.execute("SELECT name FROM users ORDER BY name")
    users = [row[0] for row in c.fetchall()]
    conn.close()
    return users

def get_user_tasks(name):
    conn = sqlite3.connect("currys_tasks.db")
    c = conn.cursor()
    c.execute("SELECT id, task_text, is_done FROM tasks WHERE employee_name = ?", (name,))
    tasks = c.fetchall()
    conn.close()
    return tasks

def update_task_status(task_id, is_done):
    conn = sqlite3.connect("currys_tasks.db")
    c = conn.cursor()
    c.execute("UPDATE tasks SET is_done = ? WHERE id = ?", (1 if is_done else 0, task_id))
    conn.commit()
    conn.close()

# Run database setup when app starts
init_db()

# --- 3. PAGE SETUP ---
st.set_page_config(page_title="Currys Task Tracker", page_icon="✅", layout="centered")
st.title("Currys Shift Task Tracker")

# Side menu to pick who is using the app
mode = st.sidebar.radio("Choose Mode:", ["Employee Login", "Admin Dashboard (Manager)"])

# ==========================================
# MODE A: EMPLOYEE VIEW (Password Protected)
# ==========================================
if mode == "Employee Login":
    users = get_all_users()
    
    if not users:
        st.info("No employees added yet! Go to 'Admin Dashboard' in the left menu to add users.")
    else:
        st.subheader("Employee Login")
        selected_user = st.selectbox("Select your name:", users)
        entered_password = st.text_input("Enter your password:", type="password")
        
        if entered_password:
            # Check if the password matches the one saved in the database
            conn = sqlite3.connect("currys_tasks.db")
            c = conn.cursor()
            c.execute("SELECT password_hash FROM users WHERE name = ?", (selected_user,))
            result = c.fetchone()
            conn.close()
            
            if result and result[0] == make_secret_password(entered_password):
                st.success(f"Welcome, {selected_user}! Here are your tasks:")
                
                tasks = get_user_tasks(selected_user)
                
                if not tasks:
                    st.write("No tasks assigned to you right now. Enjoy your shift!")
                else:
                    # Calculate progress BEFORE drawing checkboxes
                    total_tasks = len(tasks)
                    done_tasks = sum(1 for t in tasks if t[2] == 1)
                    percent = int((done_tasks / total_tasks) * 100)
                    
                    # Draw the progress bar!
                    st.write(f"**Your Progress: {done_tasks} of {total_tasks} completed ({percent}%)**")
                    st.progress(percent / 100.0)
                    st.divider()
                    
                    # Draw a checkbox for every task
                    for task_id, task_text, is_done in tasks:
                        checked = st.checkbox(
                            task_text,
                            value=bool(is_done),
                            key=f"task_{task_id}"
                        )
                        # If the user clicks the checkbox, save it right away!
                        if checked != bool(is_done):
                            update_task_status(task_id, checked)
                            st.rerun()
            else:
                st.error("Wrong password! Please try again.")

# ==========================================
# MODE B: ADMIN VIEW (For You)
# ==========================================
elif mode == "Admin Dashboard (Manager)":
    admin_pass = st.text_input("Enter Admin Password:", type="password")
    
    # Change "currys123" to whatever secret admin password you want!
    if admin_pass == "currys123":
        tab1, tab2, tab3 = st.tabs(["📊 All Progress", "➕ Assign Tasks", "👤 Manage Employees"])
        
        # TAB 1: See everyone's progress at once
        with tab1:
            st.subheader("Team Progress Overview")
            users = get_all_users()
            if not users:
                st.write("No employees yet.")
            else:
                for user in users:
                    tasks = get_user_tasks(user)
                    total = len(tasks)
                    done = sum(1 for t in tasks if t[2] == 1)
                    pct = int((done / total) * 100) if total > 0 else 0
                    
                    st.write(f"**{user}** — {done}/{total} tasks done (**{pct}%**)")
                    st.progress(pct / 100.0)
        
        # TAB 2: Give tasks to employees
        with tab2:
            st.subheader("Assign a New Task")
            users = get_all_users()
            if not users:
                st.warning("Add an employee in the 'Manage Employees' tab first!")
            else:
                target_user = st.selectbox("Assign to:", users)
                new_task = st.text_input("Task description (e.g., Restock laptop bay, Check price tags):")
                if st.button("Add Task"):
                    if new_task.strip():
                        conn = sqlite3.connect("currys_tasks.db")
                        c = conn.cursor()
                        c.execute("INSERT INTO tasks (employee_name, task_text, is_done) VALUES (?, ?, 0)",
                                  (target_user, new_task.strip()))
                        conn.commit()
                        conn.close()
                        st.success(f"Task added for {target_user}!")
                    else:
                        st.warning("Please type a task first.")
        
        # TAB 3: Add new employees with passwords
        with tab3:
            st.subheader("Add New Employee")
            new_name = st.text_input("Employee Name:")
            new_pass = st.text_input("Set Employee Password:", type="password")
            if st.button("Create User"):
                if new_name.strip() and new_pass.strip():
                    try:
                        conn = sqlite3.connect("currys_tasks.db")
                        c = conn.cursor()
                        c.execute("INSERT INTO users (name, password_hash) VALUES (?, ?)",
                                  (new_name.strip(), make_secret_password(new_pass.strip())))
                        conn.commit()
                        conn.close()
                        st.success(f"Added {new_name}!")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("That name already exists!")
                else:
                    st.warning("Please enter both a name and a password.")
    elif admin_pass:
        st.error("Wrong Admin Password!")