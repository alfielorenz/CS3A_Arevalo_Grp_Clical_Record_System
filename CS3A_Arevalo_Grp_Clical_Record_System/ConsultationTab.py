# ConsultationLog.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, date
import mysql.connector, re
from tkcalendar import DateEntry
from customtkinter import (
    CTkFrame, CTkLabel, CTkEntry, CTkButton, CTkTextbox,
    CTkOptionMenu, CTkScrollableFrame
)

# ---------- DB CONFIG ----------
DB_CONFIG = dict(
    host="localhost",
    user="root",
    password="",
    database="clinic_dbs"
)


def db_connect():
    return mysql.connector.connect(**DB_CONFIG)


class Tooltip:
    def __init__(self, widget):
        self.widget = widget
        self.tip = None

    def show(self, text, x, y):
        if self.tip or not text:
            return
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")

        lbl = tk.Label(
            self.tip,
            text=text,
            bg="#333333",
            fg="white",
            font=("Segoe UI", 9),
            padx=6,
            pady=3
        )
        lbl.pack()

    def hide(self):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class ConsultationLog(CTkFrame):
    def __init__(self, parent, current_user="", controller=None):
        self.remove_mode = False
        self.selected_logs = set()
        super().__init__(parent, fg_color="white")
        self.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.parent = parent
        self.controller = controller
        self.raw_current_user = (current_user or "").strip()
        self.current_user = self._resolve_current_user_fullname(self.raw_current_user)
        self.hovered_item = None
        self.showing_form = False

        # ---------- TOP BAR ----------
        top = CTkFrame(self, fg_color="white", height=50)
        top.pack(fill="x", padx=10, pady=(8, 4))

        CTkLabel(top, text="Consultation Log", font=("Segoe UI", 20, "bold"),
                 text_color="#023e8a").pack(side="left", padx=5)

        # Add / Remove Buttons
        self.toggle_btn = CTkButton(top, text="Add Consultation", width=150,
                                    command=self._toggle_form)
        self.toggle_btn.pack(side="right", padx=(10, 0))

        self.remove_btn = CTkButton(top, text="Remove Consultation", width=150, fg_color="#B91C1C",
                                    hover_color="#d93636", command=self._remove_consultation)
        self.remove_btn.pack(side="right", padx=(10, 10))

        # Select / Deselect All buttons (hidden initially)
        self.select_all_btn = CTkButton(top, text="Select All", width=120,
                                        command=self._select_all_records, fg_color="#059669")
        self.select_all_btn.pack_forget()

        self.deselect_all_btn = CTkButton(top, text="Deselect All", width=120,
                                          command=self._deselect_all_records, fg_color="#B91C1C")
        self.deselect_all_btn.pack_forget()

        # ---------- CONTENT ----------
        self.content = CTkFrame(self, fg_color="white")
        self.content.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Container for search bar + table
        self.content_top = CTkFrame(self.content, fg_color="white")
        self.content_top.pack(fill="both", expand=True)

        # ---------- SEARCH BAR ----------
        self.search_bar = CTkFrame(self.content_top, fg_color="#eef7ff", height=40)
        self.search_bar.pack(fill="x", pady=(0, 8))

        # --- Search Fields ---
        CTkLabel(self.search_bar, text="Last Name:", text_color="#023e8a").pack(side="left", padx=(10, 4))
        self.search_lastname_var = tk.StringVar()
        search_last_entry = CTkEntry(self.search_bar, textvariable=self.search_lastname_var, width=140)
        search_last_entry.pack(side="left")
        search_last_entry.configure(validate="key",
                                    validatecommand=(search_last_entry.register(self._validate_name_input),
                                                     '%P'))
        self.search_lastname_var.trace_add("write", lambda *a: self.load_records())

        CTkLabel(self.search_bar, text="First Name:", text_color="#023e8a").pack(side="left", padx=(10, 4))
        self.search_firstname_var = tk.StringVar()
        search_first_entry = CTkEntry(self.search_bar, textvariable=self.search_firstname_var, width=140)
        search_first_entry.pack(side="left")
        search_first_entry.configure(validate="key",
                                     validatecommand=(search_first_entry.register(self._validate_name_input),
                                                      '%P'))
        self.search_firstname_var.trace_add("write", lambda *a: self.load_records())

        # Month field
        CTkLabel(self.search_bar, text="Month:", text_color="#023e8a").pack(side="left", padx=(10, 4))
        self.search_month_var = tk.StringVar()
        month_entry = CTkEntry(self.search_bar, textvariable=self.search_month_var, width=60)
        month_entry.pack(side="left")
        month_entry.configure(validate="key", validatecommand=(month_entry.register(self._validate_month_input), '%P'))
        self.search_month_var.trace_add("write", lambda *a: self.load_records())

        # Day field
        CTkLabel(self.search_bar, text="Day:", text_color="#023e8a").pack(side="left", padx=(10, 4))
        self.search_day_var = tk.StringVar()
        day_entry = CTkEntry(self.search_bar, textvariable=self.search_day_var, width=60)
        day_entry.pack(side="left")
        day_entry.configure(validate="key", validatecommand=(day_entry.register(self._validate_day_input), '%P'))
        self.search_day_var.trace_add("write", lambda *a: self.load_records())

        # Year field
        CTkLabel(self.search_bar, text="Year:", text_color="#023e8a").pack(side="left", padx=(10, 4))
        self.search_year_var = tk.StringVar()
        year_entry = CTkEntry(self.search_bar, textvariable=self.search_year_var, width=80)
        year_entry.pack(side="left")
        year_entry.configure(validate="key", validatecommand=(year_entry.register(self._validate_year_input), '%P'))
        self.search_year_var.trace_add("write", lambda *a: self.load_records())

        # ---------- BUILD TABLE & FORM ----------
        self._build_table_view(self.content_top)
        self._build_form_view(self.content)

        # ---------- DETAILS FRAME ----------
        self.details_frame = CTkFrame(self.content, fg_color="white")
        self.details_frame.pack(fill="both", expand=True, padx=8, pady=8)
        self.details_frame.pack_forget()

        # ---------- INITIAL LOAD ----------
        self.show_table()
        self.load_records()
        self._ensure_table()

    # ---------------- DB: ensure table exists ----------------
    def _ensure_table(self):
        try:
            conn = db_connect()
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ConsultationLog (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    LastName VARCHAR(150),
                    FirstName VARCHAR(150),
                    MiddleName VARCHAR(150),
                    Suffix VARCHAR(50),
                    Age INT,
                    SEX VARCHAR(30),
                    ContactNumber VARCHAR(80),
                    EmergencyContact VARCHAR(80),
                    Diagnosis TEXT,
                    Prescription TEXT,
                    Nurse VARCHAR(255),
                    ConsultationDate DATE,
                    NurseRecommendation TEXT,
                    CreatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
            cur.close()
            conn.close()
        except Exception:
            pass

    # ---------------- helper: resolve full name from username ----------------
    def _resolve_current_user_fullname(self, v):
        v = (v or "").strip()
        if not v:
            return ""
        if " " in v:
            return v
        try:
            conn = db_connect()
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT first_name, middle_name, last_name FROM users WHERE username=%s", (v,))
            row = cur.fetchone()
            cur.close()
            conn.close()
            if row:
                parts = []
                if row.get("first_name"):
                    parts.append(row["first_name"].strip())
                if row.get("middle_name"):
                    m = row["middle_name"].strip()
                    if m and m.upper() != "N/A":
                        parts.append(m)
                if row.get("last_name"):
                    parts.append(row["last_name"].strip())
                if parts:
                    return " ".join(parts)
        except Exception:
            pass
        return v

    # ---------------- table view ----------------
    def _build_table_view(self, parent):
        # Create a frame for the entire table section
        tvf = CTkFrame(parent, fg_color="white")
        tvf.pack(fill="both", expand=True)
        self.table_frame = tvf

        # Create treeview
        cols = ("id", "Name", "Date", "Time", "Diagnosis", "Prescription", "more")
        self.tree = ttk.Treeview(self.table_frame, columns=cols, show="headings", height=16)

        self._tree_tooltip = Tooltip(self.tree)

        # --- Place to add the style configuration ---
        style = ttk.Style()
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
        # Define a tag for hover style
        self.tree.tag_configure("hover", background="#f0f9ff")  # light blue for hover
        self.tree.tag_configure("normal", background="white")

        self.tree.heading("Name", text="Name")
        self.tree.heading("Date", text="Date")
        self.tree.heading("Time", text="Time")
        self.tree.heading("Diagnosis", text="Diagnosis")
        self.tree.heading("Prescription", text="Prescription")
        self.tree.heading("more", text="...")

        self.tree.column("id", width=0, stretch=False)
        self.tree.column("Name", width=200, anchor="w")
        self.tree.column("Date", width=100, anchor="center")
        self.tree.column("Time", width=80, anchor="center")
        self.tree.column("Diagnosis", width=200, anchor="w")
        self.tree.column("Prescription", width=200, anchor="w")
        self.tree.column("more", width=45, anchor="center")

        # Pack treeview with proper geometry
        self.tree.pack(fill="both", expand=True)

        # bindings
        self.tree.bind("<Double-1>", self._on_row_double)
        self.tree.bind("<ButtonRelease-1>", self._on_row_click)
        self.tree.bind("<Motion>", self._on_tree_hover)
        self.tree.bind("<Leave>", lambda e: self._tree_tooltip.hide())

        style = ttk.Style()
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))

    # ---------------- form view ----------------
    def _build_form_view(self, parent):
        ff = tk.Frame(parent, bg="white")
        self.form_frame = ff

        scroll = CTkScrollableFrame(ff, fg_color="white")
        scroll.pack(fill="both", expand=True, padx=8, pady=8)

        # Names on same row
        name_row = tk.Frame(scroll, bg="white")
        name_row.pack(fill="x", padx=6, pady=(6, 2))

        CTkLabel(name_row, text="Last Name *", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=0, column=0,
                                                                                                      sticky="w")
        self.e_last = CTkEntry(name_row, width=180, height=32, fg_color="#f7f7f7")
        self.e_last.grid(row=1, column=0, padx=(0, 6))
        self.e_last.configure(validate="key", validatecommand=(self.e_last.register(self._validate_name_input), '%P'))

        CTkLabel(name_row, text="First Name *", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=0, column=1,
                                                                                                       sticky="w")
        self.e_first = CTkEntry(name_row, width=220, height=32, fg_color="#f7f7f7")
        self.e_first.grid(row=1, column=1, padx=(0, 6))
        self.e_first.configure(validate="key", validatecommand=(self.e_first.register(self._validate_name_input), '%P'))

        CTkLabel(name_row, text="Middle Name", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=0, column=2,
                                                                                                      sticky="w")
        self.e_middle = CTkEntry(name_row, width=160, height=32, fg_color="#f7f7f7")
        self.e_middle.grid(row=1, column=2, padx=(0, 6))
        self.e_middle.configure(validate="key",
                                validatecommand=(self.e_middle.register(self._validate_name_input), '%P'))

        CTkLabel(name_row, text="Suffix", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=0, column=3,
                                                                                                 sticky="w")
        self.e_suffix = CTkEntry(name_row, width=120, height=32, fg_color="#f7f7f7")
        self.e_suffix.grid(row=1, column=3, padx=(0, 6))

        # Age/sex/contact row
        small_row = tk.Frame(scroll, bg="white")
        small_row.pack(fill="x", padx=6, pady=(8, 2))

        CTkLabel(small_row, text="Age *", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=0, column=0,
                                                                                                 sticky="w",
                                                                                                 padx=(0, 20))
        self.e_age = CTkEntry(small_row, width=80, height=32, fg_color="#f7f7f7")
        self.e_age.grid(row=1, column=0, sticky="w", padx=(0, 20))
        self.e_age.configure(validate="key",
                             validatecommand=(self.e_age.register(self._validate_age_input), '%P'))

        CTkLabel(small_row, text="Sex *", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=0, column=1,
                                                                                                    sticky="w",
                                                                                                    padx=(50, 0))
        self.sex_var = tk.StringVar(value="Male")
        sex_menu = CTkOptionMenu(small_row, variable=self.sex_var, values=["Male", "Female"], width=140)
        sex_menu.grid(row=1, column=1, sticky="w", padx=(50, 0))

        CTkLabel(small_row, text="Personal Contact *", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=2,
                                                                                                              column=0,
                                                                                                              sticky="w")
        contact_frame = tk.Frame(small_row, bg="white")
        contact_frame.grid(row=3, column=0, padx=(0, 6), sticky="w")

        # Personal Contact initialization
        self.e_contact = CTkEntry(contact_frame, width=180, height=32, fg_color="#f7f7f7")
        self.e_contact.pack(side="left")
        # Initialize after packing (clean initialization)
        self._init_contact_entry(self.e_contact, "")

        CTkLabel(small_row, text="Emergency Contact *", text_color="#000", font=("Segoe UI", 11, "bold")).grid(row=2,
                                                                                                               column=1,
                                                                                                               sticky="w")
        emergency_contact_frame = tk.Frame(small_row, bg="white")
        emergency_contact_frame.grid(row=3, column=1, padx=(0, 6), sticky="w")

        # Emergency Contact initialization
        self.e_emergency_contact = CTkEntry(emergency_contact_frame, width=180, height=32, fg_color="#f7f7f7")
        self.e_emergency_contact.pack(side="left")
        # Initialize after packing
        self._init_contact_entry(self.e_emergency_contact, "")

        # Diagnosis with auto-uppercase
        CTkLabel(scroll, text="Diagnosis *", text_color="#000", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=6,
                                                                                                    pady=(8, 2))
        self.t_diag = CTkTextbox(scroll, width=760, height=120)
        self.t_diag.pack(anchor="w", padx=6)
        # Bind event to automatically convert to uppercase
        self.t_diag.bind("<KeyRelease>", self._auto_uppercase_diagnosis)

        # Prescription
        CTkLabel(scroll, text="Prescription", text_color="#000", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=6,
                                                                                                     pady=(8, 2))
        self.t_rx = CTkTextbox(scroll, width=760, height=100)
        self.t_rx.pack(anchor="w", padx=6)

        # Nurse
        CTkLabel(scroll, text="Nurse *", text_color="#000", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=6,
                                                                                                pady=(8, 2))
        self.e_nurse = CTkEntry(scroll, width=420, height=32, fg_color="#f7f7f7")
        self.e_nurse.insert(0, self.current_user)
        self.e_nurse.configure(state="disabled")
        self.e_nurse.pack(anchor="w", padx=6)

        # Date
        CTkLabel(scroll, text="Consultation Date * (YYYY-MM-DD)", text_color="#000",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=6, pady=(8, 2))
        self.date_widget = DateEntry(scroll, width=16, date_pattern="yyyy-mm-dd")
        self.date_widget.set_date(date.today())
        self.date_widget.pack(anchor="w", padx=6)

        # Recommendation
        CTkLabel(scroll, text="Recommendation", text_color="#000", font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                                                                       padx=6,
                                                                                                       pady=(8, 2))
        self.t_rec = CTkTextbox(scroll, width=760, height=100)
        self.t_rec.pack(anchor="w", padx=6, pady=(0, 8))

        # Save/Cancel
        btns = tk.Frame(ff, bg="white")
        btns.pack(fill="x", pady=10)
        CTkButton(btns, text="Save", width=140, command=self._save_form).pack(side="left", padx=8)
        CTkButton(btns, text="Cancel", width=140, fg_color="#ff4d4d",
                  hover_color="#d93636", command=self._cancel_form).pack(side="left")

    # ---------------- Auto-uppercase for diagnosis ----------------
    def _auto_uppercase_diagnosis(self, event):
        """Automatically convert diagnosis text to uppercase as user types"""
        if event.keysym in ("BackSpace", "Delete", "Left", "Right", "Up", "Down", "Home", "End"):
            return  # Don't process navigation keys

        # Get current cursor position
        cursor_pos = self.t_diag.index(tk.INSERT)

        # Get all text and convert to uppercase
        current_text = self.t_diag.get("1.0", "end-1c")
        uppercase_text = current_text.upper()

        # Only update if text has changed (to avoid infinite loop)
        if current_text != uppercase_text:
            # Replace text with uppercase version
            self.t_diag.delete("1.0", "end")
            self.t_diag.insert("1.0", uppercase_text)

            # Restore cursor position
            self.t_diag.mark_set(tk.INSERT, cursor_pos)
            self.t_diag.see(tk.INSERT)

    # ---------------- view switching ----------------
    def _toggle_form(self):
        if self.showing_form:
            self.show_table()
        else:
            self.show_form()

    def show_table(self):
        try:
            self.form_frame.pack_forget()
        except:
            pass
        try:
            self.details_frame.pack_forget()
        except:
            pass

        self.content_top.pack(fill="both", expand=True)
        self.showing_form = False

        self.toggle_btn.pack(side="right", padx=(10, 0))
        self.remove_btn.pack(side="right", padx=(10, 10))

        self.load_records()

    def show_form(self):
        try:
            self.content_top.pack_forget()
        except:
            pass
        try:
            self.details_frame.pack_forget()
        except:
            pass

        self.form_frame.pack(fill="both", expand=True)
        self.showing_form = True

        try:
            self.remove_btn.pack_forget()
        except:
            pass
        try:
            self.toggle_btn.pack_forget()
        except:
            pass

        self._clear_form()

    def _cancel_form(self):
        self.show_table()

    def _clear_form(self):
        # Clear name fields
        for e in [self.e_last, self.e_first, self.e_middle, self.e_suffix]:
            try:
                e.configure(state="normal")
                e.delete(0, "end")
            except Exception:
                pass

        # Clear age
        try:
            self.e_age.configure(state="normal")
            self.e_age.delete(0, "end")
        except Exception:
            pass

            # Clear contact fields - UNBIND OLD BINDINGS FIRST
        try:
            # Unbind old keypress events
            self.e_contact.unbind("<KeyPress>")
            self.e_emergency_contact.unbind("<KeyPress>")

            # Re-initialize with empty values
            self._init_contact_entry(self.e_contact, "")
            self._init_contact_entry(self.e_emergency_contact, "")
        except Exception:
            pass

        # Reset nurse field
        try:
            self.e_nurse.configure(state="normal")
            self.e_nurse.delete(0, "end")
            self.e_nurse.insert(0, self.current_user)
            self.e_nurse.configure(state="disabled")
        except Exception:
            pass

        # Reset sex
        self.sex_var.set("Male")

        # Clear text boxes
        try:
            self.t_diag.delete("1.0", "end")
            self.t_rx.delete("1.0", "end")
            self.t_rec.delete("1.0", "end")
        except Exception:
            pass

        # Reset date
        try:
            self.date_widget.set_date(date.today())
        except Exception:
            pass

    # ---------------- contact entry helper ----------------
    def _init_contact_entry(self, entry, initial=""):
        entry.delete(0, "end")
        entry.insert(0, "+63 ___ ___ ____")

        digits = []

        # preload existing value
        if initial:
            nums = re.sub(r"\D", "", initial)
            if nums.startswith("63"):
                nums = nums[2:]
            digits.extend(list(nums[:10]))

        def render():
            formatted = "+63 "
            formatted += "".join(digits[:3]).ljust(3, "_")
            formatted += " "
            formatted += "".join(digits[3:6]).ljust(3, "_")
            formatted += " "
            formatted += "".join(digits[6:]).ljust(4, "_")

            entry.delete(0, "end")
            entry.insert(0, formatted)
            cursor_pos = 4 + len(digits)
            entry.icursor(cursor_pos)

        render()

        def on_key(event):
            # block cursor movement into +63
            if event.keysym in ("Left", "Home"):
                return "break"

            # backspace deletes last digit
            if event.keysym == "BackSpace":
                if digits:
                    digits.pop()
                    render()
                return "break"

            # digits only
            if event.char.isdigit():
                if len(digits) < 10:
                    digits.append(event.char)
                    render()
                return "break"

            # block everything else
            return "break"

        entry.bind("<KeyPress>", on_key)

    # ---------------- searching/loading ----------------
    def _truncate(self, text, length=120):
        if not text:
            return ""
        t = str(text).replace("\n", " ").strip()
        return (t[:length - 3] + "...") if len(t) > length else t

    def load_records(self):
        self.tree.delete(*self.tree.get_children())

        ln_q = self.search_lastname_var.get().strip().lower()
        fn_q = self.search_firstname_var.get().strip().lower()

        month_q = self.search_month_var.get().strip()
        day_q = self.search_day_var.get().strip()
        year_q = self.search_year_var.get().strip()

        try:
            conn = db_connect()
            cur = conn.cursor()
            cur.execute("""
                SELECT id, LastName, FirstName, MiddleName, Suffix,
                       ConsultationDate, CreatedAt, Diagnosis, Prescription
                FROM ConsultationLog
                ORDER BY ConsultationDate DESC, id DESC
            """)
            rows = cur.fetchall()
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("Database Error", f"Could not load records: {e}")
            return

        for r in rows:
            rid, ln, fn, mn, suf, d, created_at, diag, rx = r

            ln = ln or ""
            fn = fn or ""

            # Name filters
            if ln_q and not ln.lower().startswith(ln_q):
                continue
            if fn_q and not fn.lower().startswith(fn_q):
                continue

            # Date filters
            if d:
                d_month = str(d.month)
                d_day = str(d.day)
                d_year = str(d.year)
            else:
                d_month = d_day = d_year = ""

            if month_q and month_q != d_month:
                continue
            if day_q and day_q != d_day:
                continue
            if year_q and year_q != d_year:
                continue

            # Display name
            fullname = f"{ln}, {' '.join(p for p in [fn, mn, suf] if p)}".strip()

            diag_t = self._truncate(diag, 120)
            rx_t = self._truncate(rx, 120)

            if self.remove_mode:
                checkbox = "☑" if rid in self.selected_logs else "☐"
                display_name = f"{checkbox} {fullname}"
            else:
                display_name = fullname

            # Format date and time
            date_str = d.strftime("%m/%d/%Y") if d else ""
            time_str = created_at.strftime("%I:%M %p") if created_at else ""

            self.tree.insert(
                "",
                "end",
                values=(rid, display_name, date_str, time_str, diag_t, rx_t, "..."),
                tags=("normal",)
            )

    # ---------------- save ----------------
    def _save_form(self):
        last = self.e_last.get().strip().upper()
        first = self.e_first.get().strip().upper()
        middle = self.e_middle.get().strip().upper()
        suffix = self.e_suffix.get().strip().upper()
        age = self.e_age.get().strip()
        sex = self.sex_var.get().strip()
        contact = self.e_contact.get().strip()
        emergency_contact = self.e_emergency_contact.get().strip()
        diagnosis = self.t_diag.get("1.0", "end").strip().upper()  #Ensures uppercase binding
        prescription = self.t_rx.get("1.0", "end").strip()
        nurse = self.current_user.strip()
        rec = self.t_rec.get("1.0", "end").strip()
        date_s = self.date_widget.get_date().strftime("%Y-%m-%d")

        # Check required fields
        required_fields = [
            ("Last Name", last),
            ("First Name", first),
            ("Age", age),
            ("Sex", sex),
            ("Contact Number", contact),
            ("Emergency Contact", emergency_contact),
            ("Diagnosis", diagnosis),
            ("Consultation Date", date_s)
        ]

        missing_fields = []
        for field_name, field_value in required_fields:
            if not field_value:
                missing_fields.append(field_name)

        if missing_fields:
            messagebox.showwarning("Missing Required Fields",
                                   f"Please fill in the following required fields:\n• " + "\n• ".join(missing_fields))
            return

        # Validate name fields
        if not self._validate_name_input(last) or not self._validate_name_input(first) or (
                middle and not self._validate_name_input(middle)):
            messagebox.showwarning("Invalid Name", "Name fields can only contain letters and spaces.")
            return

        # Validate age
        if not self._validate_age_input(age):
            messagebox.showwarning("Invalid Input", "Age must be a number.")
            return

        try:
            age_val = int(age)
            if age_val <= 0 or age_val > 120:
                messagebox.showwarning("Invalid Age", "Please enter a valid age (1-120).")
                return
        except Exception:
            messagebox.showwarning("Invalid Input", "Age must be a valid number.")
            return

        # Contact number validation
        contact_digits = ""
        for char in contact[4:]:
            if char.isdigit():
                contact_digits += char

        if len(contact_digits) != 10:
            messagebox.showwarning(
                "Invalid Contact Number",
                "Contact number must have exactly 10 digits after +63."
            )
            return

        # Emergency contact validation
        emergency_digits = ""
        for char in emergency_contact[4:]:
            if char.isdigit():
                emergency_digits += char

        if len(emergency_digits) != 10:
            messagebox.showwarning(
                "Invalid Emergency Contact",
                "Emergency contact must have exactly 10 digits after +63."
            )
            return

        try:
            date_obj = datetime.strptime(date_s, "%Y-%m-%d").date()
        except Exception:
            messagebox.showwarning("Invalid Date", "Date must be YYYY-MM-DD.")
            return

        try:
            conn = db_connect()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO ConsultationLog
                (LastName, FirstName, MiddleName, Suffix, Age, Sex, ContactNumber,
                 EmergencyContact, Diagnosis, Prescription, Nurse, ConsultationDate, NurseRecommendation)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (last, first, middle, suffix, age_val, sex, contact,
                  emergency_contact, diagnosis, prescription, nurse, date_obj, rec))
            conn.commit()
            cur.close()
            conn.close()
            messagebox.showinfo("Saved", "Consultation saved.")
            self.show_table()
        except Exception as e:
            messagebox.showerror("Database Error", f"Could not save record: {e}")

    # ---------------- validation methods ----------------
    def _validate_name_input(self, value):
        if value == "":
            return True
        return all(c.isalpha() or c == " " for c in value)

    def _validate_age_input(self, value):
        return value.isdigit() or value == ""

    def _validate_month_input(self, new_value):
        if new_value == "":
            return True
        if not new_value.isdigit():
            return False
        if len(new_value) > 2:
            return False
        try:
            month = int(new_value)
            return 1 <= month <= 12
        except ValueError:
            return False

    def _validate_day_input(self, new_value):
        if new_value == "":
            return True
        if not new_value.isdigit():
            return False
        if len(new_value) > 2:
            return False
        try:
            day = int(new_value)
            return 1 <= day <= 31
        except ValueError:
            return False

    def _validate_year_input(self, new_value):
        if new_value == "":
            return True
        if not new_value.isdigit():
            return False
        if len(new_value) > 4:
            return False
        try:
            int(new_value)
            return True
        except ValueError:
            return False

    # ---------------- remove mode ----------------
    def _on_row_double(self, event):
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        rid = int(self.tree.item(row_id, "values")[0])

        if self.remove_mode:
            if rid in self.selected_logs:
                self.selected_logs.remove(rid)
            else:
                self.selected_logs.add(rid)
            self._update_tree_checkboxes()
        else:
            self._show_consultation_details_in_frame(rid)

    def _on_row_click(self, event):
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        rid = int(self.tree.item(row_id, "values")[0])

        if self.remove_mode:
            if rid in self.selected_logs:
                self.selected_logs.remove(rid)
            else:
                self.selected_logs.add(rid)
            self._update_tree_checkboxes()

    def _remove_consultation(self):
        if self.remove_mode:
            if not self.selected_logs:
                messagebox.showwarning("No Selection", "Please select one or more consultations to remove.")
                return

            confirm = messagebox.askyesno(
                "Confirm Delete",
                f"Are you sure you want to remove {len(self.selected_logs)} consultation(s)?"
            )
            if not confirm:
                return

            try:
                conn = db_connect()
                cur = conn.cursor()
                cur.executemany("DELETE FROM ConsultationLog WHERE id=%s", [(rid,) for rid in self.selected_logs])
                conn.commit()
                cur.close()
                conn.close()

                messagebox.showinfo("Deleted", f"{len(self.selected_logs)} consultation(s) removed successfully.")
                self._toggle_remove_mode(False)
            except Exception as e:
                messagebox.showerror("Database Error", f"Could not remove consultations: {e}")
        else:
            self._toggle_remove_mode(True)

    def _toggle_remove_mode(self, enable=True):
        self.remove_mode = enable
        self.selected_logs.clear()

        if enable:
            self.toggle_btn.configure(text="Cancel", command=lambda: self._toggle_remove_mode(False))
            self.remove_btn.configure(text="Remove", fg_color="#B91C1C", hover_color="#d93636")
            self.select_all_btn.pack(side="right", padx=(10, 0))
            self.deselect_all_btn.pack_forget()
        else:
            self.toggle_btn.configure(text="Add Consultation", command=self._toggle_form)
            self.remove_btn.configure(text="Remove Consultation", fg_color="#B91C1C", hover_color="#d93636")
            self.select_all_btn.pack_forget()
            self.deselect_all_btn.pack_forget()

        self.load_records()

    def _update_tree_checkboxes(self):
        for item in self.tree.get_children():
            rid = int(self.tree.item(item, "values")[0])
            name = self.tree.item(item, "values")[1]

            if name.startswith("☑") or name.startswith("☐"):
                name = name[1:].lstrip()

            checkbox = "☑" if rid in self.selected_logs else "☐"
            self.tree.item(item, values=(rid, f"{checkbox} {name}", *self.tree.item(item, "values")[2:]))

        if self.remove_mode:
            if self.selected_logs:
                self.deselect_all_btn.pack(side="right", padx=(6, 0))
            else:
                self.deselect_all_btn.pack_forget()

    def _select_all_records(self):
        all_ids = [int(self.tree.item(item, "values")[0]) for item in self.tree.get_children()]
        self.selected_logs = set(all_ids)
        self._update_tree_checkboxes()

    def _deselect_all_records(self):
        self.selected_logs.clear()
        self._update_tree_checkboxes()

    # ---------------- details view ----------------
    def _show_consultation_details_in_frame(self, record_id):
        try:
            self.content_top.pack_forget()
        except:
            pass
        try:
            self.form_frame.pack_forget()
        except:
            pass

        for w in self.details_frame.winfo_children():
            w.destroy()

        self.details_frame.pack(fill="both", expand=True)
        self.showing_form = False

        self.toggle_btn.pack_forget()
        self.remove_btn.pack_forget()

        if not hasattr(self, "back_btn"):
            self.back_btn = CTkButton(self.toggle_btn.master, text="Back to List", width=150,
                                      command=self._back_from_details)
        self.back_btn.pack(side="right", padx=(10, 10))

        try:
            conn = db_connect()
            cur = conn.cursor()
            cur.execute("""
                SELECT LastName, FirstName, MiddleName, Suffix, Age, Sex, ContactNumber,
                       EmergencyContact, Diagnosis, Prescription, Nurse, ConsultationDate, 
                       CreatedAt, NurseRecommendation
                FROM ConsultationLog WHERE id=%s
            """, (record_id,))
            r = cur.fetchone()
            cur.close()
            conn.close()
        except Exception as e:
            messagebox.showerror("Database Error", f"Could not fetch details: {e}")
            return

        if not r:
            messagebox.showerror("Error", "Record not found.")
            return

        ln, fn, mn, suf = (r[0] or ""), (r[1] or ""), (r[2] or ""), (r[3] or "")
        fullname = f"{ln}, {' '.join([p for p in [fn, mn, suf] if p])}".strip()
        CTkLabel(self.details_frame, text=fullname, font=("Segoe UI", 16, "bold"), text_color="#023e8a").pack(
            anchor="w", pady=8)

        meta_frame = CTkFrame(self.details_frame, fg_color="white")
        meta_frame.pack(fill="x", pady=4)

        def meta_label(title, value):
            f = CTkFrame(meta_frame, fg_color="white")
            f.pack(side="left", padx=8)
            CTkLabel(f, text=title, font=("Segoe UI", 10, "bold"), text_color="#023e8a").pack(anchor="w")
            CTkLabel(f, text=str(value or ""), font=("Segoe UI", 11), text_color="#000").pack(anchor="w")

        meta_label("Age", r[4])
        meta_label("Sex", r[5])
        meta_label("Date", r[11].strftime("%Y-%m-%d") if r[11] else "")
        meta_label("Time", r[12].strftime("%I:%M %p") if r[12] else "")
        meta_label("Nurse", r[10])
        meta_label("Personal Contact", r[6] or "")
        meta_label("Emergency Contact", r[7] or "")

        body = CTkScrollableFrame(self.details_frame, fg_color="white", width=760, height=360)
        body.pack(fill="both", expand=True, padx=6, pady=(8, 6))

        def collapsible(parent, title, text, collapsed_height=4):
            card = CTkFrame(parent, fg_color="#f7f9fb", corner_radius=8)
            card.pack(fill="x", pady=6)
            header = CTkFrame(card, fg_color="#f7f9fb")
            header.pack(fill="x", padx=8, pady=(8, 4))

            CTkLabel(header, text=title, text_color="#023e8a", font=("Segoe UI", 12, "bold")).pack(side="left")
            toggle_btn = CTkButton(header, text="Expand", width=100)
            toggle_btn.pack(side="right", padx=6)

            content_frame = CTkFrame(card, fg_color="#ffffff", corner_radius=6)
            content_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

            txt = tk.Text(content_frame, height=collapsed_height, width=75, wrap="word", bd=0, padx=6, pady=6)
            txt.insert("1.0", text or "")
            txt.config(state="disabled", bg=content_frame.cget("fg_color"))
            txt.pack(fill="both", expand=True)

            def _toggle():
                if toggle_btn.cget("text") == "Expand":
                    toggle_btn.configure(text="Collapse")
                    txt.config(height=12)
                else:
                    toggle_btn.configure(text="Expand")
                    txt.config(height=collapsed_height)

            toggle_btn.configure(command=_toggle)
            return card

        collapsible(body, "Diagnosis", r[8] or "", collapsed_height=4)
        collapsible(body, "Prescription", r[9] or "", collapsed_height=3)
        collapsible(body, "Recommendation", r[13] or "", collapsed_height=3)

    def _back_from_details(self):
        try:
            self.details_frame.pack_forget()
        except:
            pass

        try:
            self.back_btn.pack_forget()
        except:
            pass

        self.content_top.pack(fill="both", expand=True)

        self.toggle_btn.pack(side="right", padx=(10, 0))
        self.remove_btn.pack(side="right", padx=(10, 10))

        self.load_records()

    def _on_tree_hover(self, event):
        row_id = self.tree.identify_row(event.y)
        # Remove hover style from previous item
        if self.hovered_item:
            # Reset the previous item's tags to "normal"
            self.tree.item(self.hovered_item, tags=("normal",))
            self.hovered_item = None

        if row_id:
            # Add hover style to the new item
            self.tree.item(row_id, tags=("hover",))
            self.hovered_item = row_id

            # Show tooltip if on "more" column
            col = self.tree.identify_column(event.x)
            if col == "#7":
                x = self.tree.winfo_rootx() + event.x + 10
                y = self.tree.winfo_rooty() + event.y + 10
                self._tree_tooltip.show("More Details", x, y)
            else:
                self._tree_tooltip.hide()
        else:
            self._tree_tooltip.hide()