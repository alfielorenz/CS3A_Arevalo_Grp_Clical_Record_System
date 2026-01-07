import os, mysql.connector, shutil, re, time, threading, json, sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import date, datetime, timedelta
from PIL import Image
from customtkinter import CTkFrame, CTkLabel, CTkEntry, CTkButton, CTkOptionMenu, CTkScrollableFrame, CTkImage
from tkcalendar import DateEntry

DB_CONFIG = dict(host="localhost", user="root", password="", database="clinic_dbs")
ALLOWED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"]
UPLOAD_DIR = "./uploads"

def db_connect():
    return mysql.connector.connect(**DB_CONFIG)

# ---------- INPUT VALIDATORS ----------
def format_ph_number(number):
    digits = re.sub(r"\D", "", number)
    if digits.startswith("63"):
        digits = digits[2:]
    digits = digits[:10]
    parts = []
    if len(digits) >= 3:
        parts.append(digits[:3])
    elif digits:
        parts.append(digits)
    if len(digits) >= 6:
        parts.append(digits[3:6])
    elif len(digits) > 3:
        parts.append(digits[3:])
    if len(digits) > 6:
        parts.append(digits[6:])
    return "+63 " + " ".join(parts)
def letters_and_space(P):
    return all(c.isalpha() or c == " " for c in P)
def only_numbers_input(P):
    return P.isdigit() or P == ""
def ensure_medical_columns():
    TABLES = {
        "Student": {
            "Birthdate": "DATE",
            "BloodType": "VARCHAR(5)",
            "Sex": "VARCHAR(10)",
            "Age": "INT",
            "Street": "VARCHAR(255)",
            "Barangay": "VARCHAR(255)",
            "City": "VARCHAR(255)",
            "Province": "VARCHAR(255)",
            "ZipCode": "VARCHAR(10)",
            "ContactNumber": "VARCHAR(20)",
            "EmergencyNumber": "VARCHAR(20)"
        },
        "Personnel": {
            "Birthdate": "DATE",
            "BloodType": "VARCHAR(5)",
            "Sex": "VARCHAR(10)",
            "Age": "INT",
            "Street": "VARCHAR(255)",
            "Barangay": "VARCHAR(255)",
            "City": "VARCHAR(255)",
            "Province": "VARCHAR(255)",
            "ZipCode": "VARCHAR(10)",
            "ContactNumber": "VARCHAR(20)",
            "EmergencyNumber": "VARCHAR(20)"
        }
    }

    conn = db_connect()
    cur = conn.cursor()

    for table, columns in TABLES.items():
        cur.execute(f"SHOW COLUMNS FROM {table}")
        existing = {row[0] for row in cur.fetchall()}

        for col, col_type in columns.items():
            if col not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}")

    conn.commit()
    cur.close()
    conn.close()


MAX_FILE_SIZE = 3 * 1024 * 1024  # 3 MB in bytes


class Tooltip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tipwindow = None
        self.id = None
        self.x = self.y = 0
        widget.bind("<Enter>", self.enter)
        widget.bind("<Leave>", self.leave)
        widget.bind("<Motion>", self.motion)

    def enter(self, event=None):
        self.show_tip(event)

    def leave(self, event=None):
        self.hide_tip()

    def motion(self, event=None):
        if self.tipwindow:
            self.tipwindow.geometry(f"+{event.x_root + 10}+{event.y_root + 10}")

    def show_tip(self, event=None):
        if self.tipwindow or not self.text:
            return
        x = event.x_root + 10
        y = event.y_root + 10
        self.tipwindow = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(tw, text=self.text, justify="left",
                         background="#ffffe0", relief="solid", borderwidth=1,
                         font=("Segoe UI", 10))
        label.pack(ipadx=5, ipady=2)

    def hide_tip(self):
        if self.tipwindow:
            self.tipwindow.destroy()
            self.tipwindow = None

# ---------------------- MEDICAL FILE TAB ----------------------
class MedicalFileTab(CTkFrame):
    STUDENT_FIELDS = {
        "Basic Information": [
            ("Full Name", "FULL_NAME"),
            ("Age", "Age"),
            ("Sex", "Sex"),
            ("Birthdate", "Birthdate"),
            ("Blood Type", "BloodType"),
        ],
        "Contact Information": [
            ("Contact No.", "ContactNumber"),
            ("Emergency No.", "EmergencyNumber"),
            ("Address", "FULL_ADDRESS"),
        ],
        "Academic Information": [
            ("Program", "Program"),
            ("Year Created", "YearCreated"),
        ]
    }

    PERSONNEL_FIELDS = {
        "Basic Information": [
            ("Full Name", "FULL_NAME"),
            ("Age", "Age"),
            ("Sex", "Sex"),
            ("Birthdate", "Birthdate"),
            ("Blood Type", "BloodType"),
        ],
        "Contact Information": [
            ("Contact No.", "ContactNumber"),
            ("Emergency No.", "EmergencyNumber"),
            ("Address", "FULL_ADDRESS"),
        ],
        "Work Information": [
            ("Department", "Department"),
            ("Personnel Type", "PersonnelType"),
            ("Year Created", "YearCreated"),
        ]
    }
    def __init__(self, parent):
        super().__init__(parent, fg_color="#f9faff")
        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        # State
        self.search_widgets = {}
        self.editing_folder_id = None
        self.active_tab = tk.StringVar(value="Student")
        self.selected_folder_id = None
        self.in_folder_view = False
        self.in_add_folder_view = False
        self.in_details_view = False
        self.in_edit_mode = False
        self.folder_fullnames = {}
        self.folder_checks = {}
        self.folder_delete_mode = False
        self.file_delete_mode = False
        self.file_widgets = {}
        self.selected_files = set()
        self.selected_file = None
        self.add_folder_widgets = {}
        self.open_files = set()
        self.hovered_item = None


        # Test if uploads directory exists
        if not os.path.exists(UPLOAD_DIR):
            print(f"WARNING: UPLOAD_DIR doesn't exist! Creating it...")
            os.makedirs(UPLOAD_DIR, exist_ok=True)

        # List contents of uploads directory
        if os.path.exists(UPLOAD_DIR):
            print(f"Contents of {UPLOAD_DIR}:")
            for item in os.listdir(UPLOAD_DIR):
                print(f"  - {item}")

        # Top Tabs
        self.top_frame = CTkFrame(self, fg_color="white")
        self.top_frame.pack(fill="x", padx=10, pady=10)

        self.tab_buttons = {}
        for i, tab_name in enumerate(["Student", "Personnel"]):
            btn = CTkButton(
                self.top_frame,
                text=tab_name,
                width=120,
                fg_color="white",
                text_color="#64748B",
                corner_radius=10,
                command=lambda name=tab_name: self.switch_tab(name)
            )
            btn.pack(side="left", padx=(0 if i == 0 else 8))
            self.tab_buttons[tab_name] = btn
        self._update_tab_ui()

        # Search Frame
        self.search_frame = CTkFrame(self, fg_color="#eef7ff")
        self.search_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.search_entries = {}
        self._build_search_inputs()

        # Folder Buttons
        self.folder_frame = CTkFrame(self, fg_color="white")
        self.folder_frame.pack(fill="x", padx=10, pady=(0, 10))
        self._build_folder_buttons()

        # Content Frame
        self.content_frame = CTkFrame(self, fg_color="white")
        self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._build_table()
        ensure_medical_columns()

        self.load_records()
    # ------------------ Update UI State ------------------
    def _update_ui_state(self):

        """Update the UI based on the current mode."""
        # First, hide unnecessary components based on the state
        for w in [self.top_frame, self.search_frame, self.folder_frame, self.content_frame]:
            w.pack_forget()  # Hide all of them initially

            # Handle different views
        if self.in_add_folder_view:
            # Show only the add folder UI elements
            self.folder_frame.pack(fill="x", padx=10, pady=(0, 10))
            self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        elif self.in_details_view:
            # Hide folder frame buttons in details view
            self.folder_frame.pack_forget()
            self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        elif self.in_folder_view:
            # Hide folder frame buttons when inside a folder
            self.folder_frame.pack_forget()
            self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        else:
            # Show default views (tabs, search, folder buttons) - only in main list view
            self.top_frame.pack(fill="x", padx=10, pady=10)
            self.search_frame.pack(fill="x", padx=10, pady=(0, 10))
            self.folder_frame.pack(fill="x", padx=10, pady=(0, 10))
            self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def switch_tab(self, tab_name=None):
        if tab_name:
            self.active_tab.set(tab_name)
        # Reset delete modes, selection, etc.
        if self.folder_delete_mode:
            self.exit_folder_delete_mode()
        self.selected_folder_id = None
        self.in_folder_view = False
        self._build_search_inputs()
        self.load_records()
        self._update_ui_state()
        self._update_tab_ui()

    def _update_tab_ui(self):
        for name, btn in self.tab_buttons.items():
            if name == self.active_tab.get():
                btn.configure(fg_color="#3B82F6", text_color="white")
            else:
                btn.configure(fg_color="white", text_color="#64748B")

    def on_folder_checkbox(self, folder_id, var):
        """Update folder_checks when a checkbox is clicked."""
        self.folder_checks[folder_id] = bool(var.get())
        self.update_folder_buttons()
    # ---------------------- SEARCH INPUTS ----------------------
    def _build_search_inputs(self):
        # Clear previous widgets
        for w in self.search_frame.winfo_children():
            w.destroy()
        self.search_entries.clear()
        # Initialize search_widgets dictionary
        self.search_widgets = {}

        tab = self.active_tab.get()
        entries = []

        # Basic filters
        last_name_entry = CTkEntry(self.search_frame, width=150)
        first_name_entry = CTkEntry(self.search_frame, width=150)
        year_entry = CTkEntry(self.search_frame, width=120)
        # --- VALIDATION REGISTRATION ---
        vcmd_letters = self.register(lambda p: p.replace(" ", "").isalpha() or p == "")
        vcmd_numbers = self.register(lambda p: p.isdigit() or p == "")

        # --- BLOCK NUMBERS IN NAME FILTERS ---
        last_name_entry.configure(validate="key", validatecommand=(vcmd_letters, "%P"))
        first_name_entry.configure(validate="key", validatecommand=(vcmd_letters, "%P"))

        # --- BLOCK LETTERS IN YEAR FILTER ---
        year_entry.configure(validate="key", validatecommand=(vcmd_numbers, "%P"))

        entries.extend([
            ("LAST NAME:", last_name_entry, "last_name"),
            ("FIRST NAME:", first_name_entry, "first_name"),
            ("YEAR CREATED:", year_entry, "year")
        ])

        if tab == "Student":
            program_var = tk.StringVar(value="ALL")
            program_dropdown = CTkOptionMenu(
                self.search_frame,
                values=["ALL", "IT", "HM", "CS", "BSE"],
                variable=program_var,
                command=lambda val: self.load_records()  # reload on change
            )
            entries.append(("PROGRAM:", program_dropdown, "program"))

        else:  # Personnel
            # Department and Personnel Type dropdowns
            department_var = tk.StringVar(value="ALL")
            personnel_type_var = tk.StringVar(value="ALL")

            # Department dropdown
            department_dropdown = CTkOptionMenu(
                self.search_frame,
                values=["ALL", "IT", "CS", "BSE"],
                variable=department_var,
                command=lambda val: self.on_department_change(department_var, personnel_type_var)
            )

            self.search_widgets["department"] = department_dropdown

            # Personnel Type dropdown
            personnel_type_dropdown = CTkOptionMenu(
                self.search_frame,
                values=["ALL", "Staff", "Instructor"],
                variable=personnel_type_var,
                command=lambda val: self.update_department_filter(personnel_type_var, department_var)
            )

            entries.extend([
                ("DEPARTMENT:", department_dropdown, "department"),
                ("PERSONNEL TYPE:", personnel_type_dropdown, "personnel_type")
            ])

        # Place widgets in grid
        col = 0
        for text, widget, key in entries:
            CTkLabel(self.search_frame, text=text, font=("Segoe UI", 10), anchor="w").grid(
                row=0, column=col, padx=4, pady=2, sticky="w"
            )
            widget.grid(row=1, column=col, padx=4, pady=2, sticky="ew")
            self.search_entries[key] = widget

            # Bind entry changes
            if isinstance(widget, CTkEntry):
                widget.bind("<KeyRelease>", lambda e: self.load_records())

            # Bind option menu changes for Student program dropdown
            elif isinstance(widget, CTkOptionMenu) and key == "program":
                widget.configure(command=lambda val: self.load_records())

            col += 1

        # Make columns expand equally
        for i in range(col):
            self.search_frame.grid_columnconfigure(i, weight=1)
    # ---------------------- FOLDER BUTTONS ----------------------
    def _build_folder_buttons(self):
        for w in self.folder_frame.winfo_children():
            w.destroy()

        self.btn_add_or_cancel = CTkButton(self.folder_frame, text="ADD FOLDER", command=self.add_or_cancel_folder)
        self.btn_add_or_cancel.pack(side="left", padx=8, pady=5)

        self.btn_remove_mode = CTkButton(self.folder_frame, text="REMOVE FOLDER",
                                         command=self.toggle_folder_delete_mode, fg_color="#B91C1C")
        self.btn_remove_mode.pack(side="left", padx=8, pady=5)

        self.btn_select_all_folders = CTkButton(self.folder_frame, text="SELECT ALL", command=self.select_all_folders,
                                                fg_color="#059669")
        self.btn_select_all_folders.pack_forget()

        self.btn_deselect_all_folders = CTkButton(self.folder_frame, text="DESELECT ALL",
                                                  command=self.deselect_all_folders, fg_color="#B91C1C")
        self.btn_deselect_all_folders.pack_forget()
    def add_or_cancel_folder(self):
        # If currently in ADD view → cancel add
        if self.in_add_folder_view:
            self.exit_add_folder_view()
            return

        # If currently in REMOVE mode → cancel remove
        if self.folder_delete_mode:
            self.exit_folder_delete_mode()
            return

        # Otherwise → enter ADD view
        self.show_add_folder_view()
    # ---------------------- TABLE ----------------------
    def _build_table(self):
        for w in self.content_frame.winfo_children():
            w.destroy()

        tab = self.active_tab.get()

        if not self.in_folder_view and not self.in_details_view:
            # Create container with treeview and scrollbar
            container = CTkFrame(self.content_frame, fg_color="white")
            container.pack(fill="both", expand=True, padx=5, pady=5)

            cols = ("Name", "Year Created", "Program") if tab == "Student" else ("Name", "Year Created", "Department",
                                                                                 "Personnel Type")

            self.tree = ttk.Treeview(container, columns=cols, show="headings", height=20)

            # Configure style
            style = ttk.Style()
            style.theme_use("clam")
            style.configure("Treeview",
                            background="white",
                            foreground="black",
                            rowheight=25,
                            fieldbackground="white",
                            font=("Segoe UI", 10))
            style.configure("Treeview.Heading",
                            background="#f0f0f0",
                            foreground="black",
                            relief="flat",
                            font=("Segoe UI", 10, "bold"))
            style.map("Treeview", background=[("selected", "#d1e7ff")])

            for c in cols:
                self.tree.heading(c, text=c)
                self.tree.column(c, anchor="w", width=150)

            # Create scrollbar
            scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
            self.tree.configure(yscrollcommand=scrollbar.set)

            # Grid layout
            self.tree.grid(row=0, column=0, sticky="nsew")
            scrollbar.grid(row=0, column=1, sticky="ns")

            container.grid_rowconfigure(0, weight=1)
            container.grid_columnconfigure(0, weight=1)

            self.tree.bind("<Double-1>", self.open_folder)
            self.tree.bind("<ButtonRelease-1>", self.on_checkbox_click)

            # Hover effects
            self.tree.bind("<Enter>", self.on_tree_enter)
            self.tree.bind("<Leave>", self.on_tree_leave)
            self.tree.bind("<Motion>", self.on_tree_motion)

        elif self.in_details_view:
            return

        else:
            self.show_files_for_folder(self.selected_folder_id)

    def show_folder_details(self, folder_id):
        self.selected_folder_id = folder_id
        self.in_details_view = True
        self.in_folder_view = False
        self.in_edit_mode = False
        if not folder_id:
            return

        # Clear UI
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        table = "Student" if self.active_tab.get() == "Student" else "Personnel"

        conn = mysql.connector.connect(**DB_CONFIG)
        cur = conn.cursor(dictionary=True)

        cur.execute(f"SELECT * FROM {table} WHERE id=%s", (folder_id,))
        data = cur.fetchone()

        cur.close()
        conn.close()

        if not data:
            return

        # Store the current folder_id for editing
        self.selected_folder_id = folder_id
        self.in_details_view = True
        self.in_folder_view = False
        self.in_edit_mode = False  # Make sure edit mode is false

        # ---- Derived fields ----

        # Create full name in UPPERCASE
        first_name = data.get("FirstName", "")
        middle_name = data.get("MiddleName", "")
        last_name = data.get("LastName", "")
        suffix = data.get("Suffix", "")

        # Build name parts
        name_parts = []
        if first_name:
            name_parts.append(first_name.upper())
        if middle_name:
            name_parts.append(middle_name.upper())
        if suffix:
            name_parts.append(suffix.upper())
        if last_name:
            name_parts.append(last_name.upper())

        data["FULL_NAME"] = " ".join(name_parts)

        # Create full address with UPPERCASE components
        street = data.get("Street", "")
        barangay = data.get("Barangay", "")
        city = data.get("City", "")
        province = data.get("Province", "")
        zip_code = data.get("ZipCode", "")

        # Build address parts in uppercase
        address_parts = []
        if street:
            address_parts.append(street.upper())
        if barangay:
            address_parts.append(barangay.upper())
        if city:
            address_parts.append(city.upper())
        if province:
            address_parts.append(province.upper())
        if zip_code:
            address_parts.append(zip_code)  # Keep zip code as is (numbers)

        data["FULL_ADDRESS"] = ", ".join(address_parts)

        fields = self.STUDENT_FIELDS if table == "Student" else self.PERSONNEL_FIELDS

        # ---- Single Scrollable Container ----
        scrollable_frame = CTkScrollableFrame(self.content_frame, fg_color="#f9faff")
        scrollable_frame.pack(fill="both", expand=True)

        # ---- Header (inside scrollable frame) ----
        header_frame = CTkFrame(scrollable_frame, fg_color="white", height=60)
        header_frame.pack(fill="x", padx=20, pady=(10, 20))
        header_frame.pack_propagate(False)  # Keep fixed height

        CTkLabel(
            header_frame,
            text="INFORMATION",
            font=("Segoe UI", 30, "bold"),
            text_color="#023e8a"
        ).pack(side="left", padx=10, pady=10)

        # Back button to return to folder files
        btn_back = CTkButton(
            header_frame,
            text="← BACK TO FOLDER",
            fg_color="#64748B",
            command=lambda: self.show_files_for_folder(folder_id)
        )
        btn_back.pack(side="right", padx=10, pady=10)

        # Edit button
        btn_edit = CTkButton(
            header_frame,
            text="EDIT",
            fg_color="#3B82F6",
            command=lambda: self.edit_folder_details(data)
        )
        btn_edit.pack(side="right", padx=5, pady=10)

        # ---- Compact layout ----
        for section, items in fields.items():
            section_frame = CTkFrame(scrollable_frame, fg_color="#f8fbff", corner_radius=8)
            section_frame.pack(fill="x", pady=6, padx=20)

            CTkLabel(
                section_frame,
                text=section,
                font=("Segoe UI", 14, "bold"),
                text_color="#1b3a57"
            ).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(6, 4))

            row = 1
            for label, key in items:
                value = data.get(key, "—")
                if value in (None, ""):
                    value = "—"

                CTkLabel(
                    section_frame,
                    text=f"{label}:",
                    font=("Segoe UI", 12, "bold"),
                    text_color="#333"
                ).grid(row=row, column=0, sticky="w", padx=10, pady=2)

                CTkLabel(
                    section_frame,
                    text=str(value),
                    font=("Segoe UI", 12),
                    text_color="#555",
                    wraplength=300,
                    justify="left"
                ).grid(row=row, column=1, sticky="w", padx=6, pady=2)

                row += 1

        # Hide folder frame buttons
        self.folder_frame.pack_forget()
    def edit_folder_details(self, data):
        """Enter edit mode with pre-filled data."""
        # Save the current folder ID
        self.editing_folder_id = data["id"]
        self.in_edit_mode = True
        self.in_details_view = False
        self.in_folder_view = False

        # Hide the folder frame buttons
        self.folder_frame.pack_forget()

        # Clear content and show edit form
        for w in self.content_frame.winfo_children():
            w.destroy()

        # Show the add folder view with pre-filled data
        self.show_add_folder_view(prefill=data)

        # Update the cancel button to return to details view
        self.btn_add_or_cancel.configure(
            text="CANCEL",
            command=self.cancel_edit_and_return_to_details
        )

        # Update the save button to use save_edit_changes
        self.btn_remove_mode.configure(
            text="SAVE CHANGES",
            fg_color="#059669",
            command=self.save_edit_changes
        )
    # Add a separate save method for edit mode:
    def save_edit_changes(self):
        """Save changes made in edit mode and return to details view."""
        w = self.add_folder_widgets

        #Use correct keys for required fields
        required = ["LAST_NAME", "FIRST_NAME", "SEX", "BIRTHDATE", "CONTACT", "EMERGENCY", "CITY", "PROVINCE", "ZIP"]
        missing_fields = []
        for f in required:
            value = w[f].get() if hasattr(w[f], "get") else ""
            if not str(value).strip():
                missing_fields.append(f.replace('_', ' '))
        if missing_fields:
            messagebox.showerror("ERROR", f"Required fields missing: {', '.join(missing_fields)}")
            return

        # Format and validate birthdate
        try:
            birthdate = datetime.strptime(w["BIRTHDATE"].get(), "%m/%d/%Y").date()
        except ValueError:
            messagebox.showerror("ERROR", "Invalid birthdate.")
            return

        def valid_phone(v):
            digits = re.sub(r"\D", "", v)
            if digits.startswith("63"):
                digits = digits[2:]
            if digits.startswith("0"):
                digits = digits[1:]
            return len(digits) == 10

        if not valid_phone(w["CONTACT"].get()) or not valid_phone(w["EMERGENCY"].get()):
            messagebox.showerror("ERROR", "Contact and Emergency numbers must contain exactly 10 digits.")
            return

        try:
            conn = db_connect()
            cur = conn.cursor()
            table = "Student" if self.active_tab.get() == "Student" else "Personnel"

            if table == "Student":
                cur.execute("""
                            UPDATE Student SET
                                LastName=%s, FirstName=%s, MiddleName=%s, Suffix=%s,
                                Age=%s, Sex=%s, Birthdate=%s, BloodType=%s,
                                ContactNumber=%s, EmergencyNumber=%s,
                                Street=%s, Barangay=%s, City=%s, Province=%s, ZipCode=%s,
                                Program=%s
                            WHERE id=%s
                        """, (
                    w["LAST_NAME"].get(),
                    w["FIRST_NAME"].get(),
                    w["MIDDLE_NAME"].get(),
                    w["SUFFIX"].get(),
                    w["AGE"].get(),
                    w["SEX"].get(),
                    birthdate,
                    w["BLOOD_TYPE"].get(),
                    w["CONTACT"].get(),
                    w["EMERGENCY"].get(),
                    w["STREET"].get(),
                    w["BARANGAY"].get(),
                    w["CITY"].get(),
                    w["PROVINCE"].get(),
                    w["ZIP"].get(),
                    w["PROGRAM"].get(),
                    self.editing_folder_id
                ))
            else:
                #Get the correct department and personnel type values
                department = w["DEPARTMENT"].get()
                personnel_type = w["PERSONNEL TYPE"].get()

                # If department is N/A, automatically set personnel type to Staff
                if department == "N/A":
                    personnel_type = "Staff"

                cur.execute("""
                            UPDATE Personnel SET
                                LastName=%s, FirstName=%s, MiddleName=%s, Suffix=%s,
                                Age=%s, Sex=%s, Birthdate=%s, BloodType=%s,
                                ContactNumber=%s, EmergencyNumber=%s,
                                Street=%s, Barangay=%s, City=%s, Province=%s, ZipCode=%s,
                                Department=%s, PersonnelType=%s
                            WHERE id=%s
                        """, (
                    w["LAST_NAME"].get(),
                    w["FIRST_NAME"].get(),
                    w["MIDDLE_NAME"].get(),
                    w["SUFFIX"].get(),
                    w["AGE"].get(),
                    w["SEX"].get(),
                    birthdate,
                    w["BLOOD_TYPE"].get(),
                    w["CONTACT"].get(),
                    w["EMERGENCY"].get(),
                    w["STREET"].get(),
                    w["BARANGAY"].get(),
                    w["CITY"].get(),
                    w["PROVINCE"].get(),
                    w["ZIP"].get(),
                    department,
                    personnel_type,
                    self.editing_folder_id
                ))

            conn.commit()
            cur.close()
            conn.close()

            # Update the folder_fullnames cache with the new name
            last_name = w["LAST_NAME"].get().upper()
            first_name = w["FIRST_NAME"].get().upper()
            fullname = f"{last_name}, {first_name}"
            self.folder_fullnames[self.editing_folder_id] = fullname

            messagebox.showinfo("Success", "Changes saved successfully!")

        except Exception as e:
            messagebox.showerror("ERROR", str(e))
            return

        # Save the folder_id before clearing it
        saved_folder_id = self.editing_folder_id

        # Clear editing state
        self.in_edit_mode = False
        self.editing_folder_id = None
        self.add_folder_widgets.clear()

        # Reset buttons to default state
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(
            text="REMOVE FOLDER",
            fg_color="#B91C1C",
            command=self.toggle_folder_delete_mode
        )

        # Return to folder details view (not files view)
        self.show_folder_details(saved_folder_id)

    # Add exit_edit_mode method:
    def exit_edit_mode(self):
        """Exit edit mode and clean up."""
        self.in_edit_mode = False
        self.editing_folder_id = None
        self.add_folder_widgets.clear()

        # Don't show folder frame buttons when exiting edit mode
        # They should only appear in the main folder list view
        self.folder_frame.pack_forget()

        # Reset buttons to default state
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(
            text="REMOVE FOLDER",
            fg_color="#B91C1C",
            command=self.toggle_folder_delete_mode
        )
    def back_to_folder_files(self):
        """Return from details view to the folder files view."""
        self.in_details_view = False
        self.in_folder_view = True

        # Don't show folder frame buttons when returning to folder files
        self.folder_frame.pack_forget()

        self.show_files_for_folder(self.selected_folder_id)

    def remove_folder(self):
        """Remove folders directly from the filesystem and database."""
        if not getattr(self, "folder_delete_mode", False):
            return

        checked = [fid for fid, val in self.folder_checks.items() if val]
        if not checked:
            messagebox.showinfo("No Selection", "No folders checked.")
            return

        if not messagebox.askyesno("CONFIRM",
                                   f"DELETE {len(checked)} FOLDER(S)?\nThis action is irreversible."):
            return

        deleted_count = 0

        try:
            for folder_id in checked:
                # Get folder info before deletion
                table = "Student" if self.active_tab.get() == "Student" else "Personnel"
                conn = db_connect()
                cur = conn.cursor()

                # Fetch folder name for confirmation or logging
                cur.execute(f"SELECT LastName, FirstName FROM {table} WHERE id=%s", (folder_id,))
                result = cur.fetchone()

                if result:
                    last_name, first_name = result
                    folder_name = f"{last_name.upper()}, {first_name.upper()}"

                    folder_dir = os.path.join(UPLOAD_DIR, str(folder_id))
                    # Check if folder exists
                    if os.path.exists(folder_dir):
                        # Remove folder and all its contents
                        shutil.rmtree(folder_dir)
                        print(f"Deleted folder: {folder_dir}")

                    # Delete folder record from database
                    cur.execute(f"DELETE FROM {table} WHERE id=%s", (folder_id,))
                    conn.commit()
                    deleted_count += 1

                cur.close()
                conn.close()

            if deleted_count > 0:
                messagebox.showinfo("Success", f"{deleted_count} folder(s) deleted successfully.")
            else:
                messagebox.showinfo("Info", "No folders were deleted.")

        except Exception as e:
            messagebox.showerror("ERROR", f"Deletion failed: {e}")
            return

        # Clear checks
        for fid in checked:
            self.folder_checks.pop(fid, None)

        self.folder_delete_mode = False
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(text="REMOVE FOLDER", fg_color="#B91C1C",
                                       command=self.toggle_folder_delete_mode)
        self.reset_search_filters()
        self.load_records()
    def open_folder(self, event):
        """Open folder and show its details."""
        # Get the row under the cursor (double-clicked)
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return  # Clicked empty space

        # Convert to int (folder ID)
        folder_id = int(row_id)

        if self.folder_delete_mode:
            # In folder delete mode, toggle checkbox
            self.folder_checks[folder_id] = not self.folder_checks.get(folder_id, False)
            fullname = self.folder_fullnames.get(folder_id, "")
            checkbox = "☑" if self.folder_checks[folder_id] else "☐"
            old = self.tree.item(row_id, "values")
            self.tree.item(row_id, values=(f"{checkbox} {fullname}", *old[1:]))
            self.update_folder_buttons()
            return

        # Normal folder open (not in delete mode)
        self.selected_folder_id = folder_id
        self.in_folder_view = True
        self.in_details_view = False  # Ensure we're in folder view, not details view

        self._update_ui_state()  # Refresh the UI

        # Show the files associated with the folder
        self.show_files_for_folder(folder_id, minimal=False)

    def back_to_folders(self):
        """Return to the main folder list view from any other view."""
        # Reset all view flags
        self.in_details_view = False
        self.in_folder_view = False
        self.in_add_folder_view = False
        self.in_edit_mode = False
        self.selected_folder_id = None
        self.editing_folder_id = None

        # Clear any edit mode widgets
        self.add_folder_widgets.clear()

        # Reset buttons to default state
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(
            text="REMOVE FOLDER",
            fg_color="#B91C1C",
            command=self.toggle_folder_delete_mode
        )

        # Clear ALL frames first
        for frame in [self.top_frame, self.search_frame, self.folder_frame, self.content_frame]:
            for w in frame.winfo_children():
                w.destroy()
            frame.pack_forget()

        # Now rebuild everything in the correct order
        self.top_frame = CTkFrame(self, fg_color="white")
        self.top_frame.pack(fill="x", padx=10, pady=10)

        # Rebuild tab buttons
        self.tab_buttons = {}
        for i, tab_name in enumerate(["Student", "Personnel"]):
            btn = CTkButton(
                self.top_frame,
                text=tab_name,
                width=120,
                fg_color="white",
                text_color="#64748B",
                corner_radius=10,
                command=lambda name=tab_name: self.switch_tab(name)
            )
            btn.pack(side="left", padx=(0 if i == 0 else 8))
            self.tab_buttons[tab_name] = btn



        self._update_tab_ui()

        # Rebuild search frame
        self.search_frame = CTkFrame(self, fg_color="#eef7ff")
        self.search_frame.pack(fill="x", padx=10, pady=(0, 10))
        self._build_search_inputs()

        # Rebuild folder buttons
        self.folder_frame = CTkFrame(self, fg_color="white")
        self.folder_frame.pack(fill="x", padx=10, pady=(0, 10))
        self._build_folder_buttons()

        # Rebuild content frame
        self.content_frame = CTkFrame(self, fg_color="white")
        self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._build_table()

        # Load the records
        self.load_records()

    def cancel_edit_and_return_to_details(self):
        """Cancel editing and return to details view."""
        self.in_edit_mode = False

        # Show folder details for the editing folder
        if self.editing_folder_id:
            self.show_folder_details(self.editing_folder_id)
        else:
            # Fallback: return to folder files view
            self.show_files_for_folder(self.selected_folder_id)

        # Clear editing state
        self.editing_folder_id = None
        self.add_folder_widgets.clear()

        # Reset buttons to default state
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(
            text="REMOVE FOLDER",
            fg_color="#B91C1C",
            command=self.toggle_folder_delete_mode
        )
    # ---------------------- LOAD RECORDS ----------------------
    def load_records(self):
        tab = self.active_tab.get()

        # Clear content and rebuild table
        for item in self.content_frame.winfo_children():
            item.destroy()
        self._build_table()

        if not self.in_folder_view:
            self.tree.delete(*self.tree.get_children())
            self.folder_fullnames = {}

            try:
                conn = db_connect()
                cur = conn.cursor()
                query = ""
                values = []

                # Get search/filter values
                last_name = self.search_entries.get(
                    "last_name").get().strip() if "last_name" in self.search_entries else ""
                first_name = self.search_entries.get(
                    "first_name").get().strip() if "first_name" in self.search_entries else ""
                year = self.search_entries.get("year").get().strip() if "year" in self.search_entries else ""
                program = self.search_entries.get(
                    "program").get().strip() if "program" in self.search_entries else "ALL"
                department = self.search_entries.get(
                    "department").get().strip() if "department" in self.search_entries else "ALL"
                personnel_type = self.search_entries.get(
                    "personnel_type").get().strip() if "personnel_type" in self.search_entries else "ALL"

                if tab == "Student":
                    query = "SELECT id, LastName, FirstName, YearCreated, Program FROM Student WHERE 1=1"

                    if last_name:
                        query += " AND UPPER(LastName) LIKE %s"
                        values.append(f"{last_name.upper()}%")

                    if first_name:
                        query += " AND UPPER(FirstName) LIKE %s"
                        values.append(f"{first_name.upper()}%")

                    if year:
                        query += " AND YearCreated=%s"
                        values.append(year)

                    if program != "ALL":
                        query += " AND Program=%s"
                        values.append(program)

                else:  # Personnel
                    query = (
                        "SELECT id, LastName, FirstName, YearCreated, Department, PersonnelType "
                        "FROM Personnel WHERE 1=1"
                    )

                    if last_name:
                        query += " AND UPPER(LastName) LIKE %s"
                        values.append(f"{last_name.upper()}%")

                    if first_name:
                        query += " AND UPPER(FirstName) LIKE %s"
                        values.append(f"{first_name.upper()}%")

                    if year:
                        query += " AND YearCreated=%s"
                        values.append(year)

                    # ✅ PERSONNEL TYPE FILTER (ALWAYS INDEPENDENT)
                    if personnel_type != "ALL":
                        query += " AND PersonnelType=%s"
                        values.append(personnel_type)

                    # ✅ DEPARTMENT FILTER (ALWAYS INDEPENDENT)
                    if department != "ALL":
                        query += " AND Department=%s"
                        values.append(department)

                cur.execute(query, tuple(values))

                for row in cur.fetchall():
                    folder_id = row[0]
                    fullname = f"{row[1].upper()}, {row[2].upper()}"

                    self.folder_fullnames[folder_id] = fullname
                    self.folder_checks.setdefault(folder_id, False)

                    if self.folder_delete_mode:
                        checkbox = "☑" if self.folder_checks[folder_id] else "☐"
                        display_name = f"{checkbox} {fullname}"
                    else:
                        display_name = fullname

                    if tab == "Student":
                        # Add tags to the tree item for styling
                        self.tree.insert("", "end", iid=folder_id,
                                         values=(display_name, row[3], row[4]), tags=(str(folder_id),))
                    else:
                        # Add tags to the tree item for styling
                        self.tree.insert("", "end", iid=folder_id,
                                         values=(display_name, row[3], row[4], row[5]), tags=(str(folder_id),))

                cur.close()
                conn.close()

            except Exception as e:
                messagebox.showerror("ERROR", f"Load failed: {e}")

        else:
            if self.selected_folder_id is not None:
                self.show_files_for_folder(self.selected_folder_id)
    # ----------------------FILE ----------------------
    def show_files_for_folder(self, folder_id, minimal=False):
        """Show files within a folder, including its details (if not in minimal mode)."""
        # Clear existing content in the folder view
        for w in self.content_frame.winfo_children():
            w.destroy()

        # Hide the folder frame buttons (ADD FOLDER, REMOVE FOLDER)
        self.folder_frame.pack_forget()

        # ---------- HEADER ----------
        header_frame = CTkFrame(self.content_frame, fg_color="white")
        header_frame.pack(fill="x", padx=20, pady=(15, 10))

        folder_name = self.folder_fullnames.get(folder_id, f"Folder {folder_id}")
        CTkLabel(header_frame, text=folder_name, font=("Segoe UI", 16, "bold"), anchor="w").pack(side="left")

        # Back button to return to the list of folders
        CTkButton(header_frame, text="← BACK TO FOLDERS", fg_color="#64748B", command=self.back_to_folders).pack(
            side="right", padx=(0, 10))

        # ---------- VIEW DETAILS BUTTON ----------
        self.btn_view_details = CTkButton(
            header_frame,
            text="VIEW DETAILS",
            fg_color="#3B82F6",
            command=lambda: self.show_folder_details(folder_id)
        )
        self.btn_view_details.pack(side="right", padx=5)

        # ---------- FILE GRID (for folder content) ----------
        folder_frame = CTkFrame(self.content_frame, fg_color="white")
        folder_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Create a scrollable frame to hold files
        scroll_frame = CTkScrollableFrame(folder_frame, fg_color="white")
        scroll_frame.pack(fill="both", expand=True)

        folder_dir = os.path.join(UPLOAD_DIR, str(folder_id))

        # DEBUG: Print folder directory and contents
        print(f"\n[DEBUG] Looking for files in folder: {folder_dir}")
        print(f"[DEBUG] Folder exists: {os.path.exists(folder_dir)}")

        if os.path.exists(folder_dir):
            files = os.listdir(folder_dir)
            print(f"[DEBUG] Found {len(files)} files in folder:")
            for f in files:
                print(f"  - {f}")
        else:
            files = []
            print(f"[DEBUG] Folder does not exist!")

        # Create the folder if it doesn't exist (should have been created by restore)
        if not os.path.exists(folder_dir):
            print(f"[DEBUG] Creating folder: {folder_dir}")
            os.makedirs(folder_dir, exist_ok=True)
            files = []

        self.file_widgets.clear()
        # Handle file preview logic (images or PDFs)
        PREVIEW_SIZE = 120
        files_per_row = 5
        row_frame = None

        for i, f in enumerate(files):
            if i % files_per_row == 0:
                row_frame = CTkFrame(scroll_frame, fg_color="white")
                row_frame.pack(fill="x", pady=5)

            file_frame = CTkFrame(row_frame, fg_color="white", corner_radius=10)
            file_frame.pack(side="left", padx=5, pady=5)

            ext = os.path.splitext(f)[1].lower()
            file_path = os.path.join(folder_dir, f)

            # Check if file exists
            if not os.path.exists(file_path):
                print(f"[WARNING] File doesn't exist: {file_path}")
                continue

            # Image or PDF preview handling
            if ext in [".png", ".jpg", ".jpeg"]:
                try:
                    img = Image.open(file_path)
                    img.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE))
                    ctk_img = CTkImage(img, size=(PREVIEW_SIZE, PREVIEW_SIZE))
                    preview = CTkLabel(file_frame, image=ctk_img, text="")
                    preview.image = ctk_img
                except Exception as e:
                    print(f"[ERROR] Failed to load image {f}: {e}")
                    preview = CTkLabel(file_frame, text="IMG", width=PREVIEW_SIZE, height=PREVIEW_SIZE,
                                       fg_color="#d9d9d9",
                                       corner_radius=10)
            elif ext == ".pdf":
                preview = CTkLabel(file_frame, text="PDF", width=PREVIEW_SIZE, height=PREVIEW_SIZE, fg_color="#d9d9d9",
                                   corner_radius=10)
            else:
                preview = CTkLabel(file_frame, text=ext.upper(), width=PREVIEW_SIZE, height=PREVIEW_SIZE,
                                   fg_color="#d9d9d9",
                                   corner_radius=10)

            preview.pack(padx=5, pady=5)

            # MODIFIED: Only bind double-click if NOT in delete mode
            if not self.file_delete_mode:
                preview.bind("<Double-Button-1>", lambda e, path=file_path: (self.open_file(path), "break"))

            # Add checkboxes for file selection (delete mode)
            var = tk.IntVar(value=0)
            chk = tk.Checkbutton(file_frame, variable=var)
            chk.pack_forget()

            # Bind events for single-click to toggle file selection
            preview.bind("<ButtonRelease-1>",
                         lambda e, fname=f, frame=file_frame: self.toggle_file_selection(fname, frame))
            file_frame.bind("<ButtonRelease-1>",
                            lambda e, fname=f, frame=file_frame: self.toggle_file_selection(fname, frame))

            Tooltip(file_frame, f)
            Tooltip(preview, f)

            # Store widget info (for later reference)
            self.file_widgets[f] = {"frame": file_frame, "path": file_path, "var": var, "chk": chk}

        # If no files found, show a message
        if not files:
            no_files_frame = CTkFrame(scroll_frame, fg_color="white")
            no_files_frame.pack(fill="both", expand=True, pady=50)

            CTkLabel(
                no_files_frame,
                text="No files in this folder",
                font=("Segoe UI", 14),
                text_color="#64748B"
            ).pack(pady=20)

            CTkLabel(
                no_files_frame,
                text="Use 'ADD FILE' button to add files",
                font=("Segoe UI", 12),
                text_color="#94a3b8"
            ).pack()

        # ---------- FOOTER BUTTONS ----------
        footer_frame = CTkFrame(self.content_frame, fg_color="white")
        footer_frame.pack(fill="x", padx=20, pady=(10, 15))

        # Add file and remove file buttons
        self.btn_add_or_cancel_file = CTkButton(footer_frame, text="ADD FILE", command=self.add_or_cancel_file)
        self.btn_add_or_cancel_file.pack(side="left", padx=5)

        self.btn_remove_or_delete_file = CTkButton(footer_frame, text="REMOVE FILE", fg_color="#B91C1C",
                                                   command=self.enter_remove_file_mode)
        self.btn_remove_or_delete_file.pack(side="left", padx=5)

        self.btn_select_all_files = CTkButton(footer_frame, text="SELECT ALL", fg_color="#059669",
                                              command=self.select_all_files)
        self.btn_deselect_all_files = CTkButton(footer_frame, text="DESELECT ALL", fg_color="#B91C1C",
                                                command=self.deselect_all_files)

    def add_file(self):
        files = filedialog.askopenfilenames(title="Select files",
                                            filetypes=[("Allowed files", "*.pdf *.png *.jpg *.jpeg")])
        if not files:
            return

        folder = os.path.join(UPLOAD_DIR, str(self.selected_folder_id))
        os.makedirs(folder, exist_ok=True)

        for f in files:
            filename = os.path.basename(f)
            dest_path = os.path.join(folder, filename)
            if os.path.exists(dest_path):
                if not messagebox.askyesno("Replace File?", f"{filename} already exists. Replace it?"):
                    continue
            ext = os.path.splitext(f)[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                messagebox.showwarning("Invalid file", f"{filename} is not allowed.")
                continue
            if os.path.getsize(f) > MAX_FILE_SIZE:
                messagebox.showwarning("File too large", f"{filename} exceeds 3 MB.")
                continue
            shutil.copy(f, dest_path)

        # Force refresh the folder view
        self.show_files_for_folder(self.selected_folder_id)
    def remove_file(self):
        if not self.selected_folder_id:
            messagebox.showwarning("Select Folder", "Please select a folder first!")
            return

        folder_dir = os.path.join(UPLOAD_DIR, str(self.selected_folder_id))

        if self.file_delete_mode:
            selected_files = [f for f, data in self.file_widgets.items() if data["var"].get() == 1]
            if not selected_files:
                messagebox.showinfo("No Selection", "No files selected.")
                return
            if not messagebox.askyesno("Confirm", f"Delete {len(selected_files)} selected file(s)?"):
                return
            for f in selected_files:
                file_path = os.path.join(folder_dir, f)
                if os.path.exists(file_path):
                    os.remove(file_path)
            self.file_delete_mode = False
            self.show_files_for_folder(self.selected_folder_id)
        else:
            self.file_delete_mode = True
            self.btn_select_all_files.pack(side="left", padx=5)
            self.btn_select_all_files.configure(fg_color="red")
            self.btn_remove_or_delete_file.configure(text="DELETE SELECTED")
            self.btn_add_or_cancel_file.configure(text="CANCEL")
            for data in self.file_widgets.values():
                data["chk"].pack(side="bottom")
    def add_or_delete_files(self):
        if getattr(self, "file_delete_mode", False):
            # Confirm deletion
            selected_files = [f for f, data in self.file_widgets.items() if data["var"].get() == 1]
            if not selected_files:
                messagebox.showinfo("No Selection", "No files selected.")
                return
            if not messagebox.askyesno("Confirm", f"Delete {len(selected_files)} selected file(s)?"):
                return
            folder_dir = os.path.join(UPLOAD_DIR, str(self.selected_folder_id))
            for f in selected_files:
                file_path = os.path.join(folder_dir, f)
                if os.path.exists(file_path):
                    os.remove(file_path)
            self.delete_mode = False
            self.show_files_for_folder(self.selected_folder_id)
        else:
            self.add_file()
    def add_or_cancel_file(self):
        if self.file_delete_mode:
            self.file_delete_mode = False
            self.show_files_for_folder(self.selected_folder_id)
        else:
            self.add_file()
    def open_file(self, path):
        if not os.path.exists(path):
            return

        # HARD BLOCK: same file cannot open twice
        if path in self.open_files:
            return

        # lock immediately
        self.open_files.add(path)

        def _open():
            try:
                os.startfile(path)  # Windows
            finally:
                # give OS time to launch before releasing
                time.sleep(1.5)
                self.open_files.discard(path)

        threading.Thread(target=_open, daemon=True).start()
    def select_file(self, frame, filename):
        # Clear previous highlight
        if self.selected_file:
            self.selected_file["frame"].configure(fg_color="white")

        # Highlight new selection
        frame.configure(fg_color="#d1e7ff")
        self.selected_file = self.file_widgets[filename]
    def remove_selected_file(self):
        if not self.selected_files:
            messagebox.showinfo("No Selection", "No files selected.")
            return

        if not messagebox.askyesno(
                "Confirm Delete",
                f"Delete {len(self.selected_files)} selected file(s)?"
        ):
            return

        for f in list(self.selected_files):
            try:
                os.remove(self.file_widgets[f]["path"])
            except Exception as e:
                messagebox.showerror("Error", f"Could not delete {f}: {e}")

        self.exit_file_delete_mode()
    def enter_remove_file_mode(self):
        if not self.file_widgets:
            return

        self.file_delete_mode = True

        # Add currently highlighted file to selected_files
        if self.selected_file:
            # Get the filename from the currently selected_file dict
            for fname, data in self.file_widgets.items():
                if data == self.selected_file:
                    self.selected_files.add(fname)
                    break

        self.btn_add_or_cancel_file.configure(text="CANCEL")
        self.btn_remove_or_delete_file.configure(
            text="REMOVE",
            command=self.remove_selected_file
        )

        # Show select/deselect all buttons if needed
        self.btn_select_all_files.pack(side="left", padx=5)
        if self.selected_files:
            if not self.btn_deselect_all_files.winfo_ismapped():
                self.btn_deselect_all_files.pack(side="left", padx=5)

        # Unbind double-click events to prevent file opening in delete mode
        for fname, data in self.file_widgets.items():
            # Find the preview label in the frame's children
            for child in data["frame"].winfo_children():
                if isinstance(child, CTkLabel):
                    # Unbind double-click
                    child.unbind("<Double-Button-1>")
                    break
    def exit_file_delete_mode(self):
        self.file_delete_mode = False
        self.selected_files.clear()
        self.selected_file = None  # <-- clear selected file

        self.btn_select_all_files.pack_forget()
        self.btn_deselect_all_files.pack_forget()

        self.btn_add_or_cancel_file.configure(text="ADD FILE")
        self.btn_remove_or_delete_file.configure(
            text="REMOVE FILE",
            command=self.enter_remove_file_mode
        )
        # Rebind double-click events for file opening
        for fname, data in self.file_widgets.items():
            file_path = data["path"]
            # Find the preview label in the frame's children
            for child in data["frame"].winfo_children():
                if isinstance(child, CTkLabel):
                    # Rebind double-click for file opening
                    child.bind("<Double-Button-1>",
                               lambda e, path=file_path: (self.open_file(path), "break"))
                    break

        self.show_files_for_folder(self.selected_folder_id)
    # ---------------------- FILE SELECTION ----------------------
    # Toggle file selection (highlight)
    def toggle_file_selection(self, filename, frame):
        if self.file_delete_mode:
            # DELETE MODE - only highlight/select, no opening
            if filename in self.selected_files:
                self.selected_files.remove(filename)
                frame.configure(fg_color="white")
                self.file_widgets[filename]["var"].set(0)
            else:
                self.selected_files.add(filename)
                frame.configure(fg_color="#d1e7ff")
                self.file_widgets[filename]["var"].set(1)

            if self.selected_files:
                if not self.btn_deselect_all_files.winfo_ismapped():
                    self.btn_deselect_all_files.pack(side="left", padx=5)
            else:
                self.btn_deselect_all_files.pack_forget()
        else:
            # NORMAL MODE - allow selection and opening
            if self.selected_file and self.selected_file != self.file_widgets.get(filename):
                try:
                    self.selected_file["frame"].configure(fg_color="white")
                except Exception:
                    self.selected_file = None  # old widget destroyed

            if self.selected_file == self.file_widgets.get(filename):
                frame.configure(fg_color="white")
                self.selected_file = None
            else:
                frame.configure(fg_color="#d1e7ff")
                self.selected_file = self.file_widgets.get(filename)
    # Select All (for delete mode)
    def select_all_files(self):
        self.selected_files.clear()
        for fname, data in self.file_widgets.items():
            self.selected_files.add(fname)
            data["frame"].configure(fg_color="#d1e7ff")  # highlight
        if not self.btn_deselect_all_files.winfo_ismapped():
            self.btn_deselect_all_files.pack(side="left", padx=5)
    # Deselect All
    def deselect_all_files(self):
        for fname, data in self.file_widgets.items():
            self.selected_files.discard(fname)
            data["frame"].configure(fg_color="white")  # remove highlight
        self.btn_deselect_all_files.pack_forget()
    # ----------------------FOLDER -------------------
    def toggle_folder_delete_mode(self):
        self.folder_delete_mode = not self.folder_delete_mode
        self.folder_checks.clear()

        # Clear any hover effects when entering delete mode
        if hasattr(self, 'hovered_item') and self.hovered_item:
            self.tree.tag_configure(self.hovered_item, background="white")
            self.hovered_item = None

        self.load_records()  # rebuild tree first

        if self.folder_delete_mode:
            self.btn_add_or_cancel.configure(text="CANCEL")
            self.btn_remove_mode.configure(text="REMOVE", fg_color="#B91C1C", command=self.remove_folder)

            # Always show select/deselect buttons AFTER tree is built
            self.update_folder_buttons()
        else:
            self.btn_add_or_cancel.configure(text="ADD FOLDER")
            self.btn_remove_mode.configure(text="REMOVE FOLDER", fg_color="#B91C1C",
                                           command=self.toggle_folder_delete_mode)
            self.btn_select_all_folders.pack_forget()
            self.btn_deselect_all_folders.pack_forget()
    def select_all_folders(self):
        for row in self.tree.get_children():
            fid = int(row)
            self.folder_checks[fid] = True
            fullname = self.folder_fullnames.get(fid, "")
            old = self.tree.item(row, "values")
            self.tree.item(row, values=(f"☑ {fullname}", *old[1:]))
        self.update_folder_buttons()
    def deselect_all_folders(self):
        for row in self.tree.get_children():
            fid = int(row)
            self.folder_checks[fid] = False
            fullname = self.folder_fullnames.get(fid, "")
            old = self.tree.item(row, "values")
            self.tree.item(row, values=(f"☐ {fullname}", *old[1:]))

        self.update_folder_buttons()
    def update_folder_buttons(self):
        if not getattr(self, "folder_delete_mode", False):
            self.btn_select_all_folders.pack_forget()
            self.btn_deselect_all_folders.pack_forget()
            return

        folder_ids = [int(fid) for fid in self.tree.get_children()]
        any_checked = any(self.folder_checks.get(fid, False) for fid in folder_ids)

        # Always show Select All in delete mode
        if not self.btn_select_all_folders.winfo_ismapped():
            self.btn_select_all_folders.pack(side="left", padx=8)
        self.btn_select_all_folders.configure(fg_color="#059669")

        # Show Deselect All only if at least one checked
        if any_checked:
            if not self.btn_deselect_all_folders.winfo_ismapped():
                self.btn_deselect_all_folders.pack(side="left", padx=8)
            self.btn_deselect_all_folders.configure(fg_color="#B91C1C")
        else:
            self.btn_deselect_all_folders.pack_forget()
    def on_checkbox_click(self, event):
        if not self.folder_delete_mode:
            return

        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return

        folder_id = int(row_id)
        self.folder_checks[folder_id] = not self.folder_checks.get(folder_id, False)
        fullname = self.folder_fullnames.get(folder_id, "")
        checkbox = "☑" if self.folder_checks[folder_id] else "☐"
        old = self.tree.item(row_id, "values")
        self.tree.item(row_id, values=(f"{checkbox} {fullname}", *old[1:]))

        # Keep hover effect after clicking
        if self.hovered_item and self.hovered_item == row_id:
            # Re-apply hover color to the clicked item
            self.tree.tag_configure(row_id, background="#fff3cd")

        self.update_folder_buttons()
    def reset_search_filters(self):
        """Clear all search/filter inputs to default values."""
        for key, widget in self.search_entries.items():
            if isinstance(widget, CTkEntry):
                widget.delete(0, "end")
            elif isinstance(widget, CTkOptionMenu):
                if key in ["program", "department", "personnel_type"]:
                    widget.set("ALL")
    def show_add_folder_view(self, prefill=None):
        if self.folder_delete_mode:
            self.exit_folder_delete_mode()

        self.in_add_folder_view = True
        self.in_folder_view = False
        self.in_details_view = False
        self.selected_folder_id = None

        # Clear existing content
        for w in self.content_frame.winfo_children():
            w.destroy()

        # Hide folder frame buttons when in edit mode (prefill exists)
        if prefill:
            self.folder_frame.pack_forget()
        else:
            self.folder_frame.pack(fill="x", padx=10, pady=(0, 10))

        self._update_ui_state()

        frame = CTkFrame(self.content_frame, fg_color="white")
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.add_folder_widgets.clear()

        # ---------- VALIDATORS ----------
        v_letters = self.register(letters_and_space)
        v_numbers = self.register(only_numbers_input)

        # ---------- BASIC INFO ----------
        labels = [
            ("LAST NAME", True),
            ("FIRST NAME", True),
            ("MIDDLE NAME", False),
            ("SUFFIX", False),
            ("AGE", True),
        ]

        for i, (key, required) in enumerate(labels):
            CTkLabel(frame, text=f"{key} *" if required else key).grid(
                row=(i // 4) * 2,
                column=i % 4,
                sticky="w",
                padx=5
            )

            entry = CTkEntry(frame, width=150)
            entry.grid(row=(i // 4) * 2 + 1, column=i % 4, padx=5, pady=(0, 10))

            if key != "AGE":
                entry.configure(validate="key", validatecommand=(v_letters, "%P"))

            if key == "AGE":
                entry.configure(state="readonly", fg_color="#e5e7eb")

            #Use unique keys for each widget
            if key == "LAST NAME":
                self.add_folder_widgets["LAST_NAME"] = entry
            elif key == "FIRST NAME":
                self.add_folder_widgets["FIRST_NAME"] = entry
            elif key == "MIDDLE NAME":
                self.add_folder_widgets["MIDDLE_NAME"] = entry
            elif key == "SUFFIX":
                self.add_folder_widgets["SUFFIX"] = entry
            elif key == "AGE":
                self.add_folder_widgets["AGE"] = entry

        # ---------- SEX ----------
        CTkLabel(frame, text="SEX *").grid(row=4, column=0, sticky="w", padx=5)
        sex = CTkOptionMenu(frame, values=["Male", "Female"])
        sex.grid(row=5, column=0, padx=5, pady=(0, 10), sticky="ew")
        self.add_folder_widgets["SEX"] = sex

        # ---------- BLOOD TYPE ----------
        CTkLabel(frame, text="BLOOD TYPE *").grid(row=2, column=1, sticky="w", padx=5)
        blood_type_var = tk.StringVar(value="A")
        blood_type_dropdown = CTkOptionMenu(
            frame, values=["A-", "A+", "B-", "B+", "AB-", "AB+", "O-", "O+", "N/A"], variable=blood_type_var
        )
        blood_type_dropdown.grid(row=3, column=1, padx=5, pady=5, sticky="ew")
        self.add_folder_widgets["BLOOD_TYPE"] = blood_type_dropdown

        # ---------- BIRTHDATE ----------
        CTkLabel(frame, text="BIRTHDATE * (MM/DD/YYYY)").grid(row=4, column=1, sticky="w", padx=5)
        birthdate_var = tk.StringVar(value="MM/DD/YYYY")

        birthdate_entry = CTkEntry(
            frame,
            width=100,
            textvariable=birthdate_var
        )
        birthdate_entry.grid(row=5, column=1, padx=5, pady=(0, 10), sticky="w")
        self.add_folder_widgets["BIRTHDATE"] = birthdate_entry

        # ---------- AGE CALCULATION ----------
        def calculate_age_from_string(birthdate_str):
            """Calculate age from birthdate string in MM/DD/YYYY format"""
            from datetime import datetime

            # Check if date is complete (no placeholders)
            if "M" in birthdate_str or "D" in birthdate_str or "Y" in birthdate_str:
                return None

            try:
                birthdate_value = datetime.strptime(birthdate_str, "%m/%d/%Y")
                today = datetime.today()

                age = today.year - birthdate_value.year
                if today.month < birthdate_value.month or (
                        today.month == birthdate_value.month and today.day < birthdate_value.day):
                    age -= 1

                return age if age >= 0 else None
            except ValueError:
                return None

        def update_age_from_birthdate(*args):
            """Update age field when birthdate changes"""
            birthdate_str = birthdate_var.get()
            age = calculate_age_from_string(birthdate_str)

            age_entry = self.add_folder_widgets["AGE"]
            age_entry.configure(state="normal")
            age_entry.delete(0, "end")

            if age is not None:
                age_entry.insert(0, str(age))

            age_entry.configure(state="readonly")

        # --- Birthdate input handler ---
        def birthdate_key_filter(event):
            value = birthdate_var.get()

            # Handle backspace key
            if event.keysym == "BackSpace":
                # Find the last digit position
                last_digit_pos = -1
                for i in range(len(value) - 1, -1, -1):
                    if value[i].isdigit():
                        last_digit_pos = i
                        break

                # If we found a digit, replace it with placeholder
                if last_digit_pos >= 0:
                    chars = list(value)

                    if 0 <= last_digit_pos < 2:  # MM
                        chars[last_digit_pos] = "M"
                    elif 3 <= last_digit_pos < 5:  # DD
                        chars[last_digit_pos] = "D"
                    elif 6 <= last_digit_pos < 10:  # YYYY
                        chars[last_digit_pos] = "Y"

                    birthdate_var.set("".join(chars))

                    # Position cursor after the deleted character
                    next_pos = last_digit_pos + 1
                    if next_pos < len(chars) and chars[next_pos] == "/":
                        next_pos += 1
                    birthdate_entry.icursor(next_pos)

                    update_age_from_birthdate()

                # Always prevent default backspace
                return "break"

            # Handle delete key (same as backspace)
            if event.keysym == "Delete":
                # Find the last digit position
                last_digit_pos = -1
                for i in range(len(value) - 1, -1, -1):
                    if value[i].isdigit():
                        last_digit_pos = i
                        break

                # If we found a digit, replace it with placeholder
                if last_digit_pos >= 0:
                    chars = list(value)

                    if 0 <= last_digit_pos < 2:  # MM
                        chars[last_digit_pos] = "M"
                    elif 3 <= last_digit_pos < 5:  # DD
                        chars[last_digit_pos] = "D"
                    elif 6 <= last_digit_pos < 10:  # YYYY
                        chars[last_digit_pos] = "Y"

                    birthdate_var.set("".join(chars))

                    # Position cursor after the deleted character
                    next_pos = last_digit_pos + 1
                    if next_pos < len(chars) and chars[next_pos] == "/":
                        next_pos += 1
                    birthdate_entry.icursor(next_pos)

                    update_age_from_birthdate()

                return "break"

            # Block non-numeric input
            if event.char and (event.char.isalpha() or (event.char not in "0123456789/")):
                return "break"

            # Handle numeric input
            if event.char and event.char.isdigit():
                chars = list(value)

                # Find first placeholder
                for i in range(len(chars)):
                    if chars[i] in "MDY":
                        chars[i] = event.char
                        birthdate_var.set("".join(chars))

                        # Move cursor to next position
                        next_pos = i + 1
                        if next_pos < len(chars) and chars[next_pos] == "/":
                            next_pos += 1
                        birthdate_entry.icursor(next_pos)

                        update_age_from_birthdate()
                        return "break"

                return "break"

            # Block slash input
            if event.char == "/":
                return "break"

            # Allow other keys
            return None

        # Bind events
        birthdate_entry.bind("<KeyPress>", birthdate_key_filter)
        birthdate_var.trace_add("write", update_age_from_birthdate)

        # ---------- CONTACT ----------
        CTkLabel(frame, text="CONTACT NUMBER *").grid(row=11, column=0, sticky="w", padx=5)
        contact = CTkEntry(frame)
        contact.grid(row=12, column=0, padx=5, pady=5, sticky="ew")

        CTkLabel(frame, text="EMERGENCY NUMBER *").grid(row=11, column=1, sticky="w", padx=5)
        emergency = CTkEntry(frame)
        emergency.grid(row=12, column=1, padx=5, pady=5, sticky="ew")

        self.add_folder_widgets["CONTACT"] = contact
        self.add_folder_widgets["EMERGENCY"] = emergency

        # Apply phone number format
        self._init_contact_entry(contact, initial="")
        self._init_contact_entry(emergency, initial="")

        # ---------- PROGRAM (For Student) ----------
        if self.active_tab.get() == "Student":
            CTkLabel(frame, text="PROGRAM *").grid(row=6, column=0, sticky="w", padx=5)
            program_var = tk.StringVar(value="IT")
            program_dropdown = CTkOptionMenu(
                frame, values=["IT", "HM", "CS", "BSE"], variable=program_var
            )
            program_dropdown.grid(row=7, column=0, padx=5, pady=5, sticky="ew")
            self.add_folder_widgets["PROGRAM"] = program_dropdown

        # ---------- PERSONNEL TYPE (For Personnel) ----------
        if self.active_tab.get() == "Personnel":
            CTkLabel(frame, text="PERSONNEL TYPE *").grid(row=6, column=1, sticky="w", padx=5)
            personnel_type_var = tk.StringVar(value="Staff")

            personnel_type_dropdown = CTkOptionMenu(
                frame,
                values=["Staff", "Instructor"],
                variable=personnel_type_var
            )
            personnel_type_dropdown.grid(row=7, column=1, padx=5, pady=5, sticky="ew")

            # Department selection
            CTkLabel(frame, text="DEPARTMENT *").grid(row=6, column=0, sticky="w", padx=5)
            department_var = tk.StringVar(value="N/A")
            department_dropdown = CTkOptionMenu(
                frame,
                values=["IT", "CS", "BSE", "N/A"],
                variable=department_var
            )
            department_dropdown.grid(row=7, column=0, padx=5, pady=5, sticky="ew")

            # When Staff is selected, Department should be N/A and disabled
            # When Instructor is selected, Department should be enabled
            def on_personnel_type_change(*_):
                if personnel_type_var.get() == "Staff":
                    department_var.set("N/A")
                    department_dropdown.configure(state="disabled")
                else:  # Instructor
                    department_dropdown.configure(state="normal")
                    # Set to IT by default, but user can change it
                    if department_var.get() == "N/A":
                        department_var.set("IT")

            def on_department_change(*_):
                # When Department is changed to N/A, automatically set Personnel Type to Staff
                if department_var.get() == "N/A":
                    personnel_type_var.set("Staff")
                    department_dropdown.configure(state="disabled")
                else:
                    # If Department is not N/A, set Personnel Type to Instructor
                    personnel_type_var.set("Instructor")
                    department_dropdown.configure(state="normal")

            personnel_type_var.trace_add("write", on_personnel_type_change)
            department_var.trace_add("write", on_department_change)

            # Apply initial state
            if prefill:
                personnel_type = prefill.get("PersonnelType", "Staff")
                department = prefill.get("Department", "N/A")

                personnel_type_var.set(personnel_type)
                department_var.set(department)

                if personnel_type == "Staff":
                    department_dropdown.configure(state="disabled")
                else:
                    department_dropdown.configure(state="normal")
            else:
                # Default for new folder
                department_dropdown.configure(state="disabled")

            self.add_folder_widgets["PERSONNEL TYPE"] = personnel_type_dropdown
            self.add_folder_widgets["DEPARTMENT"] = department_dropdown

        # ---------- ADDRESS ----------
        CTkLabel(frame, text="ADDRESS").grid(row=8, column=0, columnspan=4, sticky="w", padx=5)
        street = CTkEntry(frame, placeholder_text="Street")
        barangay = CTkEntry(frame, placeholder_text="Barangay")
        city = CTkEntry(frame, placeholder_text="City *")
        province = CTkEntry(frame, placeholder_text="Province *")
        zip_code = CTkEntry(frame, placeholder_text="Zip Code *")

        zip_code.configure(validate="key", validatecommand=(v_numbers, "%P"))

        street.grid(row=9, column=0, padx=5, pady=5, sticky="ew")
        barangay.grid(row=9, column=1, padx=5, pady=5, sticky="ew")
        city.grid(row=9, column=2, padx=5, pady=5, sticky="ew")
        province.grid(row=9, column=3, padx=5, pady=5, sticky="ew")
        zip_code.grid(row=10, column=0, columnspan=4, padx=5, pady=5, sticky="ew")

        self.add_folder_widgets.update({
            "STREET": street,
            "BARANGAY": barangay,
            "CITY": city,
            "PROVINCE": province,
            "ZIP": zip_code
        })

        # ---------- PREFILL (EDIT MODE) ----------
        if prefill:
            # Prefill all fields with existing data
            self.add_folder_widgets["LAST_NAME"].insert(0, prefill.get("LastName", ""))
            self.add_folder_widgets["FIRST_NAME"].insert(0, prefill.get("FirstName", ""))
            self.add_folder_widgets["MIDDLE_NAME"].insert(0, prefill.get("MiddleName", ""))
            self.add_folder_widgets["SUFFIX"].insert(0, prefill.get("Suffix", ""))

            # Set SEX
            self.add_folder_widgets["SEX"].set(prefill.get("Sex", "Male"))

            # Set BLOOD TYPE
            blood_type = prefill.get("BloodType", "A+")
            self.add_folder_widgets["BLOOD_TYPE"].set(blood_type)

            # Set BIRTHDATE
            if prefill.get("Birthdate"):
                birthdate = prefill["Birthdate"]
                if isinstance(birthdate, str):
                    birthdate = datetime.strptime(birthdate, "%Y-%m-%d").date()
                birthdate_str = birthdate.strftime("%m/%d/%Y")
                birthdate_var.set(birthdate_str)

            # Set AGE (calculated automatically from birthdate)
            update_age_from_birthdate()

            # Set CONTACT and EMERGENCY
            contact_val = prefill.get("ContactNumber", "")
            emergency_val = prefill.get("EmergencyNumber", "")

            # Initialize contact fields with existing values
            self._init_contact_entry(self.add_folder_widgets["CONTACT"], initial=contact_val)
            self._init_contact_entry(self.add_folder_widgets["EMERGENCY"], initial=emergency_val)

            # Set PROGRAM or PERSONNEL TYPE/DEPARTMENT
            if self.active_tab.get() == "Student":
                self.add_folder_widgets["PROGRAM"].set(prefill.get("Program", "IT"))
            else:
                self.add_folder_widgets["PERSONNEL TYPE"].set(prefill.get("PersonnelType", "Staff"))
                self.add_folder_widgets["DEPARTMENT"].set(prefill.get("Department", "N/A"))

            # Set ADDRESS fields
            self.add_folder_widgets["STREET"].insert(0, prefill.get("Street", ""))
            self.add_folder_widgets["BARANGAY"].insert(0, prefill.get("Barangay", ""))
            self.add_folder_widgets["CITY"].insert(0, prefill.get("City", ""))
            self.add_folder_widgets["PROVINCE"].insert(0, prefill.get("Province", ""))
            self.add_folder_widgets["ZIP"].insert(0, prefill.get("ZipCode", ""))

        # BUTTONS - Different text for edit mode
        if prefill:
            self.btn_add_or_cancel.configure(
                text="CANCEL",
                command=self.cancel_edit_and_return_to_details
            )
            self.btn_remove_mode.configure(
                text="SAVE CHANGES",
                fg_color="#059669",
                command=self.save_edit_changes
            )
        else:
            self.btn_add_or_cancel.configure(
                text="CANCEL",
                command=self.exit_add_folder_view
            )
            self.btn_remove_mode.configure(
                text="SAVE",
                fg_color="#059669",
                command=self.save_add_folder
            )

        self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
    def update_department_filter(self, personnel_type_var, department_var):
        """Ensure that Department and Personnel Type values are consistent."""
        val = personnel_type_var.get()

        if val == "Staff":
            # If Personnel Type is Staff, set Department to ALL
            department_var.set("ALL")
        elif val == "Instructor":
            # If Personnel Type is Instructor, set Department to ALL
            department_var.set("ALL")
        elif val == "ALL":
            # If Personnel Type is ALL, set Department to ALL
            department_var.set("ALL")

        # Department dropdown is always enabled
        self.search_widgets["department"].configure(state="normal")

        self.load_records()

    def on_department_change(self, department_var, personnel_type_var):
        """Ensure that Department and Personnel Type values are consistent."""
        dep = department_var.get()

        if dep == "ALL":
            # If Department is ALL, Personnel Type can be anything
            # Don't force it to ALL
            pass
        elif dep == "N/A":
            # If Department is N/A, set Personnel Type to Staff
            personnel_type_var.set("Staff")
        else:
            # If Department is specific (IT, CS, BSE), set Personnel Type to Instructor
            personnel_type_var.set("Instructor")

        self.load_records()

    def save_add_folder(self):
        # If in edit mode, save changes instead
        if self.in_edit_mode:
            self.save_edit_changes()
            return
        w = self.add_folder_widgets

        required = ["LAST_NAME", "FIRST_NAME", "SEX", "BIRTHDATE", "CONTACT", "EMERGENCY", "CITY",
                    "PROVINCE", "ZIP"]
        missing_fields = []

        for f in required:
            value = w[f].get() if hasattr(w[f], "get") else ""
            if not str(value).strip():
                # Append user-friendly field name
                missing_fields.append(f.replace('_', ' '))

        if missing_fields:
            messagebox.showwarning(
                "Missing Required Fields",
                "Please fill in the following required fields:\n• " + "\n• ".join(missing_fields)
            )
            return

        # Format and validate birthdate
        try:
            birthdate = datetime.strptime(w["BIRTHDATE"].get(), "%m/%d/%Y").date()
        except ValueError:
            messagebox.showerror("ERROR", "Invalid birthdate.")
            return

        def valid_phone(v):
            digits = re.sub(r"\D", "", v)

            # Remove country code if present
            if digits.startswith("63"):
                digits = digits[2:]

            # Remove leading 0 if present
            if digits.startswith("0"):
                digits = digits[1:]

            return len(digits) == 10

        if not valid_phone(w["CONTACT"].get()) or not valid_phone(w["EMERGENCY"].get()):
            messagebox.showerror("ERROR", "Contact and Emergency numbers must contain exactly 10 digits.")
            return

        today = date.today()

        try:
            conn = db_connect()
            cur = conn.cursor()
            table = "Student" if self.active_tab.get() == "Student" else "Personnel"

            if self.editing_folder_id:
                # Update existing folder
                if table == "Student":
                    cur.execute("""
                                UPDATE Student SET
                                    LastName=%s, FirstName=%s, MiddleName=%s, Suffix=%s,
                                    Age=%s, Sex=%s, Birthdate=%s, BloodType=%s,
                                    ContactNumber=%s, EmergencyNumber=%s,
                                    Street=%s, Barangay=%s, City=%s, Province=%s, ZipCode=%s,
                                    Program=%s
                                WHERE id=%s
                            """, (
                        w["LAST_NAME"].get(),
                        w["FIRST_NAME"].get(),
                        w["MIDDLE_NAME"].get(),
                        w["SUFFIX"].get(),
                        w["AGE"].get(),
                        w["SEX"].get(),
                        birthdate,
                        w["BLOOD_TYPE"].get(),
                        w["CONTACT"].get(),
                        w["EMERGENCY"].get(),
                        w["STREET"].get(),
                        w["BARANGAY"].get(),
                        w["CITY"].get(),
                        w["PROVINCE"].get(),
                        w["ZIP"].get(),
                        w["PROGRAM"].get(),
                        self.editing_folder_id
                    ))
                else:
                    # Get the correct department and personnel type values
                    department = w["DEPARTMENT"].get()
                    personnel_type = w["PERSONNEL TYPE"].get()

                    # If department is N/A, automatically set personnel type to Staff
                    if department == "N/A":
                        personnel_type = "Staff"

                    cur.execute("""
                                UPDATE Personnel SET
                                    LastName=%s, FirstName=%s, MiddleName=%s, Suffix=%s,
                                    Age=%s, Sex=%s, Birthdate=%s, BloodType=%s,
                                    ContactNumber=%s, EmergencyNumber=%s,
                                    Street=%s, Barangay=%s, City=%s, Province=%s, ZipCode=%s,
                                    Department=%s, PersonnelType=%s
                                WHERE id=%s
                            """, (
                        w["LAST_NAME"].get(),
                        w["FIRST_NAME"].get(),
                        w["MIDDLE_NAME"].get(),
                        w["SUFFIX"].get(),
                        w["AGE"].get(),
                        w["SEX"].get(),
                        birthdate,
                        w["BLOOD_TYPE"].get(),
                        w["CONTACT"].get(),
                        w["EMERGENCY"].get(),
                        w["STREET"].get(),
                        w["BARANGAY"].get(),
                        w["CITY"].get(),
                        w["PROVINCE"].get(),
                        w["ZIP"].get(),
                        department,
                        personnel_type,
                        self.editing_folder_id
                    ))
            else:
                # Insert new folder
                if table == "Student":
                    cur.execute("""
                                INSERT INTO Student (
                                    LastName, FirstName, MiddleName, Suffix,
                                    Age, Sex, Birthdate, BloodType,
                                    ContactNumber, EmergencyNumber,
                                    Street, Barangay, City, Province, ZipCode,
                                    Program, YearCreated
                                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            """, (
                        w["LAST_NAME"].get(),
                        w["FIRST_NAME"].get(),
                        w["MIDDLE_NAME"].get(),
                        w["SUFFIX"].get(),
                        w["AGE"].get(),
                        w["SEX"].get(),
                        birthdate,
                        w["BLOOD_TYPE"].get(),
                        w["CONTACT"].get(),
                        w["EMERGENCY"].get(),
                        w["STREET"].get(),
                        w["BARANGAY"].get(),
                        w["CITY"].get(),
                        w["PROVINCE"].get(),
                        w["ZIP"].get(),
                        w["PROGRAM"].get(),
                        today.year
                    ))
                else:
                    department = w["DEPARTMENT"].get()
                    personnel_type = w["PERSONNEL TYPE"].get()

                    # If department is N/A, automatically set personnel type to Staff
                    if department == "N/A":
                        personnel_type = "Staff"

                    cur.execute("""
                                INSERT INTO Personnel (
                                    LastName, FirstName, MiddleName, Suffix,
                                    Age, Sex, Birthdate, BloodType,
                                    ContactNumber, EmergencyNumber,
                                    Street, Barangay, City, Province, ZipCode,
                                    Department, PersonnelType, YearCreated
                                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            """, (
                        w["LAST_NAME"].get(),
                        w["FIRST_NAME"].get(),
                        w["MIDDLE_NAME"].get(),
                        w["SUFFIX"].get(),
                        w["AGE"].get(),
                        w["SEX"].get(),
                        birthdate,
                        w["BLOOD_TYPE"].get(),
                        w["CONTACT"].get(),
                        w["EMERGENCY"].get(),
                        w["STREET"].get(),
                        w["BARANGAY"].get(),
                        w["CITY"].get(),
                        w["PROVINCE"].get(),
                        w["ZIP"].get(),
                        department,
                        personnel_type,
                        today.year
                    ))

            conn.commit()
            cur.close()
            conn.close()

        except Exception as e:
            messagebox.showerror("ERROR", str(e))
            return

        # --- EXIT ADD FOLDER VIEW CORRECTLY ---
        self.in_add_folder_view = False
        self.editing_folder_id = None
        self.add_folder_widgets.clear()  # Clear widget references

        # RESET BUTTONS
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(
            text="REMOVE FOLDER",
            fg_color="#B91C1C",
            command=self.toggle_folder_delete_mode
        )

        # Cleanup state
        self.folder_delete_mode = False
        self.folder_checks.clear()

        # Reset to main view - call back_to_folders to rebuild everything
        self.back_to_folders()
    def exit_add_folder_view(self):
        # Check if we're in edit mode
        if self.in_edit_mode:
            # Return to folder files view without saving
            self.exit_edit_mode()
            # Check which folder we were editing and return to its files view
            if self.selected_folder_id:
                self.show_files_for_folder(self.selected_folder_id)
            elif self.editing_folder_id:
                self.show_files_for_folder(self.editing_folder_id)
            return

        self.in_add_folder_view = False
        self.folder_delete_mode = False
        self.folder_checks.clear()
        self.btn_select_all_folders.pack_forget()
        self.btn_deselect_all_folders.pack_forget()
        self.add_folder_widgets.clear()  # Clear widget references

        # RESET BUTTONS
        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(text="REMOVE FOLDER", fg_color="#B91C1C", command=self.toggle_folder_delete_mode)

        # Reset to main view
        self.back_to_folders()  # Use this instead of load_records()
    def exit_folder_delete_mode(self):
        self.folder_delete_mode = False
        self.folder_checks.clear()

        self.btn_select_all_folders.pack_forget()
        self.btn_deselect_all_folders.pack_forget()

        self.btn_add_or_cancel.configure(text="ADD FOLDER")
        self.btn_remove_mode.configure(
            text="REMOVE FOLDER",
            fg_color="#B91C1C",
            command=self.toggle_folder_delete_mode
        )

        self.load_records()
        self._update_ui_state()

    # ---------------------- DEPENDENCY CALLBACKS ----------------------

    # For ensuring only numeric input is allowed in the Contact and Emergency numbers
    def _init_contact_entry(self, entry, initial=""):
        """
        Initializes the contact number entry field with validation to format it correctly.
        """
        entry.delete(0, "end")
        entry.insert(0, "+63 ___ ___ ____")  # Default format
        entry.icursor(4)  # Place the cursor after +63

        digits = []  # Store the digits entered

        # Preload existing value if any (e.g., from a database)
        if initial:
            nums = re.sub(r"\D", "", initial)  # Remove non-digit characters
            if nums.startswith("63"):
                nums = nums[2:]  # Remove the country code if present
            digits.extend(list(nums[:10]))  # Only take the first 10 digits

        def render():
            """
            Renders the contact number in the format +63 XXX XXX XXXX
            """
            formatted = "+63 "
            formatted += "".join(digits[:3]).ljust(3, "_")  # Format the first 3 digits
            formatted += " "
            formatted += "".join(digits[3:6]).ljust(3, "_")  # Format the middle 3 digits (FIXED)
            formatted += " "
            formatted += "".join(digits[6:]).ljust(4, "_")  # Format the last 4 digits

            entry.delete(0, "end")
            entry.insert(0, formatted)

            # Calculate cursor position based on number of digits entered
            cursor_pos = 4  # Start after "+63 "
            if len(digits) > 0:
                cursor_pos += len(digits[:3]) + 1  # After first 3 digits and space
            if len(digits) > 3:
                cursor_pos += len(digits[3:6]) + 1  # After middle 3 digits and space
            if len(digits) > 6:
                cursor_pos += len(digits[6:])  # After last digits

            entry.icursor(cursor_pos)

        render()

        def on_key(event):
            """
            Handle keypress events to ensure that only valid digits are entered and prevent invalid inputs.
            """
            # Get current cursor position
            cursor_pos = entry.index(tk.INSERT)

            # Block cursor movement into the +63 section
            if cursor_pos < 4:
                if event.keysym in ("Left", "Home"):
                    return "break"
                # If trying to type before +63, move cursor to position 4
                if event.char.isdigit():
                    entry.icursor(4)

            # Handle backspace to delete last digit
            if event.keysym == "BackSpace":
                if digits:
                    digits.pop()
                    render()
                return "break"

            # Accept only digits (max 10 digits)
            if event.char.isdigit():
                if len(digits) < 10:
                    digits.append(event.char)
                    render()
                return "break"

            # Block all other characters
            return "break"

        # Bind the key press event to handle input
        entry.bind("<KeyPress>", on_key)

        # Also bind to focus events to ensure proper cursor placement
        def on_focus_in(event):
            if not digits:  # If no digits entered yet
                entry.icursor(4)
            else:
                render()  # Re-render to ensure proper cursor position

        entry.bind("<FocusIn>", on_focus_in)

    # Add hover effect methods
    def on_tree_enter(self, event):
        """When mouse enters the treeview"""
        self.tree.bind("<Motion>", self.on_tree_motion)

    def on_tree_leave(self, event):
        """When mouse enters the treeview"""
        self.tree.bind("<Motion>", self.on_tree_motion)

    def on_tree_motion(self, event):
        """When mouse moves over the treeview"""
        # Get the item under the cursor
        item = self.tree.identify_row(event.y)

        # If we're over a different item than before
        if item != self.hovered_item:
            # Remove hover from previous item
            if self.hovered_item:
                self.tree.tag_configure(self.hovered_item, background="white")

            # Add hover to new item (if it exists)
            if item:
                # Different hover colors based on mode
                if self.folder_delete_mode:
                    # In delete mode, highlight with a different color
                    self.tree.tag_configure(item, background="#fff3cd")  # Light yellow for delete mode
                else:
                    # Normal mode highlight
                    self.tree.tag_configure(item, background="#f0f9ff")  # Light blue for normal mode
                self.hovered_item = item
            else:
                self.hovered_item = None
