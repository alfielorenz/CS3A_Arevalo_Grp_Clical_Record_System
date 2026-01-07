# AccountTab.py
import tkinter as tk
from tkinter import filedialog, messagebox
from customtkinter import (
    CTkFrame, CTkLabel, CTkButton, CTkEntry, CTkImage, CTkScrollableFrame, CTkOptionMenu
)
from tkcalendar import DateEntry
from PIL import Image, ImageDraw
import mysql.connector, io, os, re, shutil, time
from datetime import datetime
import pywinstyles as winst

# Fallback placeholder in case placeholder_avatar missing
_CONVERSATION_FALLBACK = "/mnt/data/Screenshot 2025-11-23 151317.png"

PHOTO_DIR = "Clinic_Photos"

def db_connect():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",   # change if needed
        database="clinic_dbs"
    )

# ----------------------------
# Helper function: format +63 number
# ----------------------------
def format_ph_number(number):
    """
    Format a string of digits to +63 XXX XXX XXXX dynamically.
    Handles both raw database values and already formatted numbers.
    """
    if not number:
        return ""

    # If it's already formatted with +63 and spaces, return as is
    if number.startswith("+63 ") and " " in number:
        return number

    # Extract digits
    digits = re.sub(r"\D", "", number)

    # If the number already starts with 63 (without +), remove it
    if digits.startswith("63"):
        digits = digits[2:]

    # Take only first 10 digits
    digits = digits[:10]

    if not digits:
        return ""

    # Format with spaces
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
def center_window_on_parent(window, parent, width, height):
    """
    Centers `window` relative to `parent` (dashboard),
    not the whole screen.
    """
    parent.update_idletasks()

    parent_x = parent.winfo_rootx()
    parent_y = parent.winfo_rooty()
    parent_w = parent.winfo_width()
    parent_h = parent.winfo_height()

    x = parent_x + (parent_w // 2) - (width // 2)
    y = parent_y + (parent_h // 2) - (height // 2)

    window.geometry(f"{width}x{height}+{x}+{y}")
def letters_and_space(P):
    """Allow letters and spaces only"""
    return all(c.isalpha() or c == " " for c in P)
def only_numbers_input(P):
    """Allow numbers only in the input field."""
    return P.isdigit() or P == ""

class AccountModule:

    def __init__(self, parent, username, welcome_callback=None, dashboard = None):
        self.dashboard = dashboard
        self.username = username
        self.parent = parent
        parent.pack_propagate(False)
        parent.grid_propagate(False)

        # clear parent
        for widget in parent.winfo_children():
            widget.destroy()

        # main container
        self.frame = CTkFrame(parent, fg_color="white", corner_radius=10)
        self.frame.pack(fill="both", expand=True, padx=20, pady=20)

        # ensure photo directory exists
        if not os.path.exists(PHOTO_DIR):
            os.makedirs(PHOTO_DIR, exist_ok=True)

        # load raw user data
        self.user_data = self.load_user_data()

        # Avatar container
        self.avatar_frame = CTkFrame(
            self.frame, fg_color="transparent",
            width=150, height=150, corner_radius=75
        )
        self.avatar_frame.place(relx=0.5, rely=0.12, anchor="center")

        # load avatar
        self.load_avatar()

        # Info display fields
        info_fields = [
            ("Full Name", self.combine_full_name()),
            ("Sex", self.user_data.get("sex", "")),
            ("Age", self.user_data.get("age", "")),
            ("Birthdate", self.user_data.get("birthdate", "")),
            ("Email", self.user_data.get("email", "")),
            ("Contact Number", self.user_data.get("contact_number") or self.user_data.get("contactnumber") or ""),
            ("Address", self.get_full_address()),
            ("Position", self.user_data.get("position", "NURSE")),
        ]

        self.info_labels = {}

        left_x = 0.1
        start_y = 0.35
        spacing = 0.07

        for i, (label, value) in enumerate(info_fields):
            if label == "Email":
                display_value = value if value and str(value).strip() != "" else "N/A"
            elif label == "Contact Number":
                display_value = format_ph_number(value) if value else "N/A"
            else:
                display_value = (value.upper() if isinstance(value, str) else value) if value and str(
                    value).strip() != "" else "N/A"

            name_lbl = CTkLabel(
                self.frame,
                text=f"{label}:",
                font=("Segoe UI", 15, "bold"),
                text_color="#000000",
            )
            name_lbl.place(relx=0.1, rely=start_y + i * spacing, anchor="w")

            value_font = ("Segoe UI", 15, "italic") if display_value == "N/A" else ("Segoe UI", 15)
            value_color = "#7a7a7a" if display_value == "N/A" else "#000000"

            value_lbl = CTkLabel(
                self.frame,
                text=display_value,
                font=value_font,
                text_color=value_color
            )

            if label == "Age":
                value_lbl.configure(text=value if value else "N/A", text_color="#7a7a7a")

            value_lbl.place(relx=0.55, rely=start_y + i * spacing, anchor="w")

            self.info_labels[label] = (name_lbl, value_lbl)

        # Buttons
        self.update_info_btn = CTkButton(
            self.frame,
            text="Update Info",
            fg_color="#4e8cff",
            hover_color="#3b73d9",
            text_color="white",
            corner_radius=12,
            width=200,
            height=45,
            command=self.show_update_info_in_frame
        )
        self.update_info_btn.place(relx=0.25, rely=.95, anchor="center")

        self.update_picture_btn = CTkButton(
            self.frame,
            text="Update Picture",
            fg_color="#8585ff",
            hover_color="#6a6ae6",
            text_color="white",
            corner_radius=12,
            width=200,
            height=45,
            command=self.update_picture
        )
        self.update_picture_btn.place(relx=0.75, rely=.95, anchor="center")

        # Delete Account Button (upper-right corner)
        self.delete_account_btn = CTkButton(
            self.frame,
            text="Delete Account",
            fg_color="#ff4d4d",
            hover_color="#d93636",
            text_color="white",
            corner_radius=12,
            width=160,
            height=40,
            command=self.delete_account
        )
        self.delete_account_btn.place(relx=1.0, rely=0.0, anchor="ne", x=-10, y=10)

        self.update_info_frame = CTkScrollableFrame(
            self.frame,
            fg_color="white"
        )
        self.update_info_frame.pack(fill="both", expand=True, padx=20, pady=20)
        self.update_info_frame.pack_forget()  # hidden initially
    # --------------------
    # Load user from DB
    # --------------------
    def load_user_data(self):
        try:
            db = db_connect()
            cur = db.cursor(dictionary=True)
            cur.execute("SELECT * FROM users WHERE username=%s", (self.username,))
            data = cur.fetchone()
            cur.close()
            db.close()

            if not data:
                return {}

            # Get contact number from database (field is 'contactnumber')
            contact_number = data.get("contact_number") or ""

            return {
                "first_name": data.get("first_name") or "",
                "middle_name": data.get("middle_name") or "",
                "last_name": data.get("last_name") or "",
                "suffix_name": data.get("suffix_name") or "",
                "age": str(data.get("age") or ""),
                "position": data.get("position") or "NURSE",
                "email": data.get("email") or "",
                "sex": data.get("sex") or "",
                "birthdate": str(data.get("birthdate") or "") or "",
                "contact_number": contact_number,
                "photo_path": data.get("photo_path"),
                "street": data.get("street") or "",
                "barangay": data.get("barangay") or "",
                "city": data.get("city") or "",
                "province": data.get("province") or "",
                "zip_code": str(data.get("zip_code") or ""),
            }

        except Exception as e:
            messagebox.showerror("DB error", str(e))
            return {}

    # --------------------
    # Combine full name
    # --------------------
    def combine_full_name(self):
        f = (self.user_data.get("first_name") or "").strip()
        m = (self.user_data.get("middle_name") or "").strip()
        l = (self.user_data.get("last_name") or "").strip()
        s = (self.user_data.get("suffix_name") or "").strip()

        parts = [f]
        if m != "" and m.upper() != "N/A":
            parts.append(m)
        if l != "":
            parts.append(l)
        if s != "" and s.upper() != "N/A":
            parts.append(s)

        return " ".join(parts)

    def get_full_address(self):
        parts = []

        street = self.user_data.get("street", "").strip()
        barangay = self.user_data.get("barangay", "").strip()
        city = self.user_data.get("city", "").strip()
        province = self.user_data.get("province", "").strip()
        zip_code = self.user_data.get("zip_code", "").strip()

        # Only include street and barangay if they exist
        if street:
            parts.append(street)
        if barangay:
            parts.append(barangay)

        # Always include city, province, and zip if they exist
        if city:
            parts.append(city)
        if province:
            parts.append(province)
        if zip_code:
            parts.append(zip_code)

        # Combine with commas
        return ", ".join(parts) if parts else "N/A"

    # --------------------
    # Circular image helper
    # --------------------
    def make_circular_pil(self, pil_img, size=(150, 150)):
        pil_img = pil_img.convert("RGBA").resize(size, Image.LANCZOS)
        mask = Image.new("L", size, 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, size[0], size[1]), fill=255)
        out = Image.new("RGBA", size, (0, 0, 0, 0))
        out.paste(pil_img, (0, 0), mask)
        return out

    # --------------------
    # Load profile picture
    # --------------------
    def load_avatar(self):
        self.clear_avatar()  # always clear old first

        photo_val = self.user_data.get("photo_path")
        pil_img = None

        if isinstance(photo_val, (bytes, bytearray)):
            try:
                pil_img = Image.open(io.BytesIO(photo_val))
            except Exception:
                pil_img = None

        if pil_img is None and photo_val and isinstance(photo_val, str):
            try_path = photo_val
            if not os.path.isabs(try_path):
                try_path = os.path.join(os.getcwd(), photo_val)
            if os.path.exists(try_path):
                try:
                    pil_img = Image.open(try_path)
                except Exception:
                    pil_img = None

        if pil_img is None:
            placeholder = os.path.join(PHOTO_DIR, "placeholder_avatar.png")
            if os.path.exists(placeholder):
                try:
                    pil_img = Image.open(placeholder)
                except Exception:
                    pil_img = Image.new("RGB", (150, 150), "#bcd4ff")
            elif os.path.exists(_CONVERSATION_FALLBACK):
                try:
                    pil_img = Image.open(_CONVERSATION_FALLBACK)
                except Exception:
                    pil_img = Image.new("RGB", (150, 150), "#bcd4ff")
            else:
                pil_img = Image.new("RGB", (150, 150), "#bcd4ff")

        circ = self.make_circular_pil(pil_img)

        # Always create CTkImage
        self.avatar_ctk_image = CTkImage(light_image=circ, dark_image=circ, size=(150, 150))

        # Assign to label safely
        if hasattr(self, "avatar_label"):
            self.avatar_label.configure(image=self.avatar_ctk_image)
            self.avatar_label.image = self.avatar_ctk_image
        else:
            self.avatar_label = CTkLabel(self.avatar_frame, image=self.avatar_ctk_image, text="")
            self.avatar_label.pack(expand=True, fill="both")

    def clear_avatar(self):
        if hasattr(self, "avatar_label") and self.avatar_label is not None:
            self.avatar_label.configure(image=None)
            self.avatar_label.image = None
        if hasattr(self, "avatar_ctk_image"):
            self.avatar_ctk_image = None

    # --------------------
    # Update picture
    # --------------------
    def update_picture(self):
        file = filedialog.askopenfilename(
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.webp")]
        )
        if not file:
            return

        allowed = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
        if not file.lower().endswith(allowed):
            messagebox.showerror("Invalid File", "Only image formats allowed.")
            return

        # ----- Limit file size to 3 MB -----
        file_size = os.path.getsize(file)  # size in bytes
        max_size = 3 * 1024 * 1024  # 3 MB in bytes
        if file_size > max_size:
            messagebox.showerror("File Too Large", "Please select an image smaller than 3 MB.")
            return
        # -----------------------------------

        try:
            img = Image.open(file)
            img.load()
        except Exception:
            messagebox.showerror("Error", "Invalid image.")
            return

        confirm = tk.Toplevel()
        confirm.title("Confirm Update")
        confirm.resizable(False, False)
        confirm.configure(bg="#ffffff")

        center_window_on_parent(confirm, self.dashboard.window, 380, 190)
        box = CTkFrame(confirm, fg_color="white", corner_radius=14)
        box.pack(fill="both", expand=True, padx=20, pady=20)

        CTkLabel(
            box,
            text="Update Profile Picture?",
            font=("Segoe UI", 18, "bold"),
            text_color="#1b3a57"
        ).pack(pady=(6, 4))

        CTkLabel(
            box,
            text="Are you sure you want to replace your current picture?",
            font=("Segoe UI", 13),
            text_color="#333333"
        ).pack(pady=(0, 12))

        btn_frame = CTkFrame(box, fg_color="white")
        btn_frame.pack(pady=6)

        def proceed():
            confirm.destroy()
            self._save_new_picture(file)

        CTkButton(
            btn_frame,
            text="Yes, Update",
            fg_color="#4e8cff",
            hover_color="#3b73d9",
            text_color="white",
            width=140,
            height=38,
            corner_radius=10,
            command=proceed
        ).grid(row=0, column=0, padx=8)

        CTkButton(
            btn_frame,
            text="Cancel",
            fg_color="#ff4d4d",
            hover_color="#d93636",
            text_color="white",
            width=140,
            height=38,
            corner_radius=10,
            command=confirm.destroy
        ).grid(row=0, column=1, padx=8)

        confirm.grab_set()

    def _save_new_picture(self, file):
        try:
            old_path = self.user_data.get("photo_path")
            if old_path and isinstance(old_path, str):
                old_path_abs = os.path.join(os.getcwd(), old_path) if not os.path.isabs(old_path) else old_path
            else:
                old_path_abs = None

            ext = os.path.splitext(file)[1].lower()
            safe_name = f"{self.username}_{int(time.time())}{ext}"
            dest_path = os.path.join(PHOTO_DIR, safe_name)

            shutil.copy2(file, dest_path)
            db_path = os.path.relpath(dest_path)

            db = db_connect()
            cur = db.cursor()
            cur.execute("UPDATE users SET photo_path=%s WHERE username=%s", (db_path, self.username))
            db.commit()
            cur.close()
            db.close()

            if old_path_abs and os.path.exists(old_path_abs) and "placeholder_avatar.png" not in old_path_abs:
                try:
                    os.remove(old_path_abs)
                except Exception:
                    pass

            self.user_data["photo_path"] = db_path
            self.load_avatar()  # reload avatar safely
            messagebox.showinfo("Success", "Profile picture updated successfully.")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to update picture:\n{e}")

    # --------------------
    # Update Info Popup
    # --------------------
    def show_update_info_in_frame(self):
        # -------- Hide main profile UI  --------
        self.avatar_frame.place_forget()

        for lbl_pair in self.info_labels.values():
            lbl_pair[0].place_forget()
            lbl_pair[1].place_forget()

        self.update_info_btn.place_forget()
        self.update_picture_btn.place_forget()
        self.delete_account_btn.place_forget()

        # -------- Clear frame --------
        for w in self.update_info_frame.winfo_children():
            w.destroy()

        # -------- Initialize entries dictionary --------
        self.entries = {}

        # -------- Title --------
        CTkLabel(
            self.update_info_frame,
            text="Update Profile Information",
            font=("Segoe UI", 20, "bold"),
            text_color="#1b3a57"
        ).pack(pady=(10, 15))

        # -------- Main form container with compact padding --------
        main_form_frame = CTkFrame(self.update_info_frame, fg_color="transparent")
        main_form_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        # -------- Section 1: Name Information --------
        name_section = CTkFrame(main_form_frame, fg_color="transparent")
        name_section.pack(fill="x", pady=(0, 15))

        CTkLabel(
            name_section,
            text="Name Information",
            font=("Segoe UI", 14, "bold"),
            text_color="#1b3a57"
        ).pack(anchor="w", pady=(0, 8))

        # Name fields grid
        name_grid = CTkFrame(name_section, fg_color="transparent")
        name_grid.pack(fill="x")

        # Row 1: First and Last Name (required)
        CTkLabel(name_grid, text="First Name *", font=("Segoe UI", 12)).grid(
            row=0, column=0, padx=(0, 10), pady=2, sticky="w"
        )
        CTkLabel(name_grid, text="Last Name *", font=("Segoe UI", 12)).grid(
            row=0, column=1, padx=(10, 0), pady=2, sticky="w"
        )

        first_name_entry = CTkEntry(name_grid, width=160, height=32, corner_radius=6)
        first_name_entry.insert(0, self.user_data.get("first_name", ""))
        first_name_entry.grid(row=1, column=0, padx=(0, 10), pady=(0, 5), sticky="w")
        self.entries["first_name"] = first_name_entry

        last_name_entry = CTkEntry(name_grid, width=160, height=32, corner_radius=6)
        last_name_entry.insert(0, self.user_data.get("last_name", ""))
        last_name_entry.grid(row=1, column=1, padx=(10, 0), pady=(0, 5), sticky="w")
        self.entries["last_name"] = last_name_entry

        # Row 2: Middle Name and Suffix (optional)
        CTkLabel(name_grid, text="Middle Name", font=("Segoe UI", 12)).grid(
            row=2, column=0, padx=(0, 10), pady=(8, 2), sticky="w"
        )
        CTkLabel(name_grid, text="Suffix", font=("Segoe UI", 12)).grid(
            row=2, column=1, padx=(10, 0), pady=(8, 2), sticky="w"
        )

        middle_name_entry = CTkEntry(name_grid, width=160, height=32, corner_radius=6)
        middle_name_entry.insert(0, self.user_data.get("middle_name", ""))
        middle_name_entry.grid(row=3, column=0, padx=(0, 10), pady=(0, 5), sticky="w")
        self.entries["middle_name"] = middle_name_entry

        suffix_entry = CTkEntry(name_grid, width=160, height=32, corner_radius=6)
        suffix_entry.insert(0, self.user_data.get("suffix_name", ""))
        suffix_entry.grid(row=3, column=1, padx=(10, 0), pady=(0, 5), sticky="w")
        self.entries["suffix_name"] = suffix_entry

        # Add validation for First Name
        vcmd_letters = self.frame.register(lambda p: p.replace(" ", "").isalpha() or p == "")
        first_name_entry.configure(validate="key", validatecommand=(vcmd_letters, "%P"))

        # Add validation for Last Name
        last_name_entry.configure(validate="key", validatecommand=(vcmd_letters, "%P"))

        # Add validation for Middle Name
        middle_name_entry.configure(validate="key", validatecommand=(vcmd_letters, "%P"))

        # Add validation for Suffix
        suffix_entry.configure(validate="key", validatecommand=(vcmd_letters, "%P"))

        # -------- Section 2: Personal Information --------
        personal_section = CTkFrame(main_form_frame, fg_color="transparent")
        personal_section.pack(fill="x", pady=(0, 15))

        CTkLabel(
            personal_section,
            text="Personal Information",
            font=("Segoe UI", 14, "bold"),
            text_color="#1b3a57"
        ).pack(anchor="w", pady=(0, 8))

        personal_grid = CTkFrame(personal_section, fg_color="transparent")
        personal_grid.pack(fill="x")

        # Sex
        CTkLabel(personal_grid, text="Sex *", font=("Segoe UI", 12)).grid(
            row=0, column=0, padx=(0, 15), pady=2, sticky="w"
        )
        sex_opt = CTkOptionMenu(
            personal_grid,
            values=["MALE", "FEMALE", "OTHERS"],
            width=150,
            height=32,
            corner_radius=6
        )
        sex_opt.set(self.user_data.get("sex", "MALE"))
        sex_opt.grid(row=1, column=0, padx=(0, 15), pady=(0, 5), sticky="w")
        self.entries["sex"] = sex_opt

        # Birthdate
        CTkLabel(personal_grid, text="Birthdate *", font=("Segoe UI", 12)).grid(
            row=0, column=1, padx=(15, 15), pady=2, sticky="w"
        )
        birthdate_var = tk.StringVar(value="MM/DD/YYYY")
        birthdate_entry = CTkEntry(personal_grid, width=150, height=32, corner_radius=6, textvariable=birthdate_var)
        birthdate_entry.grid(row=1, column=1, padx=(15, 15), pady=(0, 5), sticky="w")
        self.entries["birthdate"] = birthdate_entry

        # Age (read-only)
        CTkLabel(personal_grid, text="Age", font=("Segoe UI", 12)).grid(
            row=0, column=2, pady=2, sticky="w"
        )
        age_entry = CTkEntry(personal_grid, width=90, height=32, corner_radius=6)
        age_entry.insert(0, self.user_data.get("age", ""))
        age_entry.configure(state="readonly", fg_color="#f0f0f0")
        age_entry.grid(row=1, column=2, pady=(0, 5), sticky="w")
        self.entries["age"] = age_entry

        # Set initial birthdate value if exists
        if self.user_data.get("birthdate"):
            try:
                dt = datetime.strptime(self.user_data["birthdate"], "%Y-%m-%d")
                birthdate_var.set(dt.strftime("%m/%d/%Y"))
            except:
                pass

        # Age calculation function
        def calculate_age_from_string(birthdate_str):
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
            birthdate_str = birthdate_var.get()
            age = calculate_age_from_string(birthdate_str)
            age_entry.configure(state="normal")
            age_entry.delete(0, "end")
            if age is not None:
                age_entry.insert(0, str(age))
            age_entry.configure(state="readonly")

        def birthdate_key_filter(event):
            value = birthdate_var.get()

            if event.keysym in ("BackSpace", "Delete"):
                last_digit_pos = -1
                for i in range(len(value) - 1, -1, -1):
                    if value[i].isdigit():
                        last_digit_pos = i
                        break
                if last_digit_pos >= 0:
                    chars = list(value)
                    if 0 <= last_digit_pos < 2:
                        chars[last_digit_pos] = "M"
                    elif 3 <= last_digit_pos < 5:
                        chars[last_digit_pos] = "D"
                    elif 6 <= last_digit_pos < 10:
                        chars[last_digit_pos] = "Y"
                    birthdate_var.set("".join(chars))
                    next_pos = last_digit_pos + 1
                    if next_pos < len(chars) and chars[next_pos] == "/":
                        next_pos += 1
                    birthdate_entry.icursor(next_pos)
                    update_age_from_birthdate()
                return "break"

            if event.char and (event.char.isalpha() or (event.char not in "0123456789/")):
                return "break"

            if event.char and event.char.isdigit():
                chars = list(value)
                for i in range(len(chars)):
                    if chars[i] in "MDY":
                        chars[i] = event.char
                        birthdate_var.set("".join(chars))
                        next_pos = i + 1
                        if next_pos < len(chars) and chars[next_pos] == "/":
                            next_pos += 1
                        birthdate_entry.icursor(next_pos)
                        update_age_from_birthdate()
                        return "break"
                return "break"

            if event.char == "/":
                return "break"

            return None

        birthdate_entry.bind("<KeyPress>", birthdate_key_filter)
        birthdate_var.trace_add("write", update_age_from_birthdate)
        update_age_from_birthdate()

        # -------- Section 3: Contact Information --------
        contact_section = CTkFrame(main_form_frame, fg_color="transparent")
        contact_section.pack(fill="x", pady=(0, 15))

        CTkLabel(
            contact_section,
            text="Contact Information",
            font=("Segoe UI", 14, "bold"),
            text_color="#1b3a57"
        ).pack(anchor="w", pady=(0, 8))

        contact_grid = CTkFrame(contact_section, fg_color="transparent")
        contact_grid.pack(fill="x")

        # Email
        CTkLabel(contact_grid, text="Email *", font=("Segoe UI", 12)).grid(
            row=0, column=0, padx=(0, 15), pady=2, sticky="w"
        )
        email_entry = CTkEntry(contact_grid, width=220, height=32, corner_radius=6)
        email_entry.insert(0, self.user_data.get("email", ""))
        email_entry.grid(row=1, column=0, padx=(0, 15), pady=(0, 5), sticky="w")
        self.entries["email"] = email_entry

        # Contact Number
        CTkLabel(contact_grid, text="Contact Number *", font=("Segoe UI", 12)).grid(
            row=0, column=1, pady=2, sticky="w"
        )
        contact_entry = CTkEntry(contact_grid, width=180, height=32, corner_radius=6)
        self._init_contact_entry(contact_entry, self.user_data.get("contact_number", ""))
        self.entries["contact_number"] = contact_entry
        contact_entry.grid(row=1, column=1, pady=(0, 5), sticky="w")

        # -------- Section 4: Address Information --------
        address_section = CTkFrame(main_form_frame, fg_color="transparent")
        address_section.pack(fill="x", pady=(0, 15))

        CTkLabel(
            address_section,
            text="Address Information",
            font=("Segoe UI", 14, "bold"),
            text_color="#1b3a57"
        ).pack(anchor="w", pady=(0, 8))

        address_grid = CTkFrame(address_section, fg_color="transparent")
        address_grid.pack(fill="x")

        # Row 1: Street and Barangay (optional)
        CTkLabel(address_grid, text="Street", font=("Segoe UI", 12)).grid(
            row=0, column=0, padx=(0, 10), pady=2, sticky="w"
        )
        CTkLabel(address_grid, text="Barangay", font=("Segoe UI", 12)).grid(
            row=0, column=1, padx=(10, 0), pady=2, sticky="w"
        )

        street_entry = CTkEntry(address_grid, width=160, height=32, corner_radius=6)
        street_entry.insert(0, self.user_data.get("street", ""))
        street_entry.grid(row=1, column=0, padx=(0, 10), pady=(0, 5), sticky="w")
        self.entries["street"] = street_entry

        barangay_entry = CTkEntry(address_grid, width=160, height=32, corner_radius=6)
        barangay_entry.insert(0, self.user_data.get("barangay", ""))
        barangay_entry.grid(row=1, column=1, padx=(10, 0), pady=(0, 5), sticky="w")
        self.entries["barangay"] = barangay_entry

        # Row 2: City, Province, ZIP (required)
        CTkLabel(address_grid, text="City *", font=("Segoe UI", 12)).grid(
            row=2, column=0, padx=(0, 10), pady=(8, 2), sticky="w"
        )
        CTkLabel(address_grid, text="Province *", font=("Segoe UI", 12)).grid(
            row=2, column=1, padx=(10, 10), pady=(8, 2), sticky="w"
        )
        CTkLabel(address_grid, text="ZIP Code *", font=("Segoe UI", 12)).grid(
            row=2, column=2, pady=(8, 2), sticky="w"
        )

        city_entry = CTkEntry(address_grid, width=140, height=32, corner_radius=6)
        city_entry.insert(0, self.user_data.get("city", ""))
        city_entry.grid(row=3, column=0, padx=(0, 10), pady=(0, 5), sticky="w")
        self.entries["city"] = city_entry

        province_entry = CTkEntry(address_grid, width=140, height=32, corner_radius=6)
        province_entry.insert(0, self.user_data.get("province", ""))
        province_entry.grid(row=3, column=1, padx=(10, 10), pady=(0, 5), sticky="w")
        self.entries["province"] = province_entry

        zip_entry = CTkEntry(address_grid, width=100, height=32, corner_radius=6)
        zip_entry.insert(0, self.user_data.get("zip_code", ""))
        zip_entry.grid(row=3, column=2, pady=(0, 5), sticky="w")
        self.entries["zip_code"] = zip_entry

        # In show_update_info_in_frame() method, after creating zip_entry:
        vcmd_numbers = self.frame.register(lambda p: p.isdigit() or p == "")
        zip_entry.configure(validate="key", validatecommand=(vcmd_numbers, "%P"))

        # -------- Buttons at bottom --------
        buttons_frame = CTkFrame(self.update_info_frame, fg_color="transparent")
        buttons_frame.pack(fill="x", padx=20, pady=(10, 20))

        button_container = CTkFrame(buttons_frame, fg_color="transparent")
        button_container.pack(anchor="center")

        CTkButton(
            button_container,
            text="Save Changes",
            fg_color="#4e8cff",
            hover_color="#3b73d9",
            text_color="white",
            width=140,
            height=38,
            corner_radius=8,
            font=("Segoe UI", 13, "bold"),
            command=self.save_info
        ).pack(side="left", padx=(0, 15))

        CTkButton(
            button_container,
            text="Cancel",
            fg_color="#e5e5e5",
            hover_color="#d6d6d6",
            text_color="#333333",
            width=140,
            height=38,
            corner_radius=8,
            font=("Segoe UI", 13),
            command=self.back_from_update_info
        ).pack(side="left")

        self.update_info_frame.pack(fill="both", expand=True)

    def back_from_update_info(self):
        self.update_info_frame.pack_forget()

        # Restore avatar
        self.avatar_frame.place(relx=0.5, rely=0.12, anchor="center")

        # Restore info labels
        left_x = 0.1
        start_y = 0.35
        spacing = 0.07

        for i, (label, pair) in enumerate(self.info_labels.items()):
            pair[0].place(relx=left_x, rely=start_y + i * spacing, anchor="w")
            pair[1].place(relx=0.55, rely=start_y + i * spacing, anchor="w")

        # Restore buttons
        self.update_info_btn.place(relx=0.25, rely=0.95, anchor="center")
        self.update_picture_btn.place(relx=0.75, rely=0.95, anchor="center")
        self.delete_account_btn.place(relx=1.0, rely=0.0, anchor="ne", x=-10, y=10)

    # --------------------
    # Save Info
    # --------------------
    def save_info(self):
        required = [
            "first_name",
            "last_name",
            "sex",
            "birthdate",
            "email",
            "contact_number",
            "city",
            "province",
            "zip_code"
        ]

        gathered = {}
        new_data = {}
        contact_number_raw = ""  # Store the raw contact number for DB

        for key, widget in self.entries.items():
            if key == "birthdate":
                # Handle birthdate from DateEntry
                val = widget.get()
                try:
                    # Convert MM/DD/YYYY to YYYY-MM-DD for DB
                    dt = datetime.strptime(val, "%m/%d/%Y")
                    val = dt.strftime("%Y-%m-%d")
                except Exception:
                    messagebox.showwarning(
                        "Invalid Birthdate",
                        "Birthdate must be in MM/DD/YYYY format."
                    )
                    return
            elif key == "sex":
                val = widget.get()
            else:
                val = widget.get().strip()

            # --------------------
            # Contact number validation: exactly 10 digits after +63
            # --------------------
            if key == "contact_number":
                # Extract digits from formatted string
                digits_only = re.sub(r"\D", "", val)

                # Remove country code if present
                if digits_only.startswith("63"):
                    digits_only = digits_only[2:]

                # Check if we have exactly 10 digits
                if len(digits_only) != 10:
                    messagebox.showwarning(
                        "Invalid Contact Number",
                        "Contact number must have exactly 10 digits after +63."
                    )
                    return

                # Format for display: +63 XXX XXX XXXX
                display_val = f"+63 {digits_only[:3]} {digits_only[3:6]} {digits_only[6:]}"

                # Store raw digits for DB (without spaces)
                contact_number_raw = f"+63{digits_only}"

                val = display_val  # Use display value for the gathered dict

            if key == "zip_code":
                if not self._validate_zip(val):
                    return

            # --------------------
            # Name fields validation
            # --------------------
            if key in ["first_name", "middle_name", "last_name"]:
                if not self._validate_name(val, key.replace("_", " ").title()):
                    return

            # Suffix validation
            if key == "suffix_name" and val != "":
                allowed_suffixes = ["JR", "SR", "II", "III", "IV", "V"]
                if val.upper() not in allowed_suffixes:
                    messagebox.showwarning(
                        "Invalid Suffix",
                        "Suffix must be one of: Jr, Sr, II, III, IV, V"
                    )
                    return

            # Email lowercase
            if key == "email":
                save_val = val.lower()
            elif key == "age":
                save_val = ""
            else:
                save_val = val.upper() if val != "" else ""

            gathered[key] = save_val
            new_data[key] = save_val

        # Required fields check
        for key in required:
            if gathered.get(key, "") == "":
                messagebox.showwarning("Missing Info", f"Please fill required field: {key.replace('_', ' ').title()}")
                return

        # Email regex
        EMAIL_REGEX = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
        if not re.match(EMAIL_REGEX, gathered.get("email", "")):
            messagebox.showwarning("Invalid Email", "Please enter a valid email address.")
            return

        # Auto-calc age
        try:
            birthdate_dt = datetime.strptime(gathered["birthdate"], "%Y-%m-%d")
            today = datetime.today()
            age_val = today.year - birthdate_dt.year - (
                    (today.month, today.day) < (birthdate_dt.month, birthdate_dt.day))
            new_data["age"] = str(age_val)
        except Exception:
            new_data["age"] = "N/A"

        # Save to DB - USE THE RAW CONTACT NUMBER
        try:
            db = db_connect()
            cur = db.cursor()
            cur.execute("""
                UPDATE users SET
                    first_name=%s,
                    middle_name=%s,
                    last_name=%s,
                    suffix_name=%s,
                    sex=%s,
                    age=%s,
                    birthdate=%s,
                    email=%s,
                    contact_number=%s,
                    street=%s,
                    barangay=%s,
                    city=%s,
                    province=%s,
                    zip_code=%s
                WHERE username=%s
            """, (
                new_data.get("first_name"),
                new_data.get("middle_name"),
                new_data.get("last_name"),
                new_data.get("suffix_name"),
                new_data.get("sex"),
                new_data.get("age"),
                new_data.get("birthdate"),
                new_data.get("email"),
                contact_number_raw,  # Use the raw contact number for DB
                new_data.get("street"),
                new_data.get("barangay"),
                new_data.get("city"),
                new_data.get("province"),
                new_data.get("zip_code"),
                self.username
            ))
            db.commit()
            cur.close()
            db.close()

            # Update user_data with both display and raw contact
            self.user_data.update(new_data)
            self.user_data["contact_number"] = gathered.get("contact_number", "")
            self.user_data["contactnumber"] = contact_number_raw  # For DB reference

            # Refresh displayed labels
            def refresh_label(name_lbl, value_lbl, raw_value, is_email=False, is_contact=False):
                if is_contact:
                    display = raw_value  # already formatted +63 XXX XXX XXXX
                else:
                    display = raw_value if is_email else raw_value.upper() if raw_value.strip() != "" else "N/A"
                value_lbl.configure(
                    text=display,
                    font=("Segoe UI", 15) if display != "N/A" else ("Segoe UI", 15, "italic"),
                    text_color="#000000" if display != "N/A" else "#7a7a7a"
                )

            # Update address label
            n_lbl, v_lbl = self.info_labels["Address"]
            v_lbl.configure(
                text=self.get_full_address(),
                font=("Segoe UI", 15) if self.get_full_address() != "N/A" else ("Segoe UI", 15, "italic"),
                text_color="#000000" if self.get_full_address() != "N/A" else "#7a7a7a"
            )

            # Update all other labels
            for label, (name_lbl, value_lbl) in self.info_labels.items():
                if label == "Address":
                    continue  # Already updated
                elif label == "Full Name":
                    refresh_label(name_lbl, value_lbl, self.combine_full_name())
                elif label == "Sex":
                    refresh_label(name_lbl, value_lbl, self.user_data.get("sex", ""))
                elif label == "Birthdate":
                    refresh_label(name_lbl, value_lbl, self.user_data.get("birthdate", ""))
                elif label == "Contact Number":
                    refresh_label(name_lbl, value_lbl, gathered.get("contact_number", ""), is_contact=True)
                elif label == "Age":
                    age_val = new_data.get("age", "N/A")
                    value_lbl.configure(
                        text=str(age_val),
                        font=("Segoe UI", 15) if age_val != "N/A" else ("Segoe UI", 15, "italic"),
                        text_color="#000000"
                    )
                elif label == "Email":
                    refresh_label(name_lbl, value_lbl, self.user_data.get("email", ""), is_email=True)

            messagebox.showinfo("Success", "Information updated successfully.")

            # AUTO-RETURN TO PROFILE DISPLAY AFTER SUCCESSFUL SAVE
            self.back_from_update_info()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to save: {e}")

    # --------------------
    # Cancel Update
    # --------------------
    def cancel_update(self):
        required = ["first_name", "last_name", "sex", "birthdate", "email", "contact_number"]
        missing = []

        for key in required:
            widget = self.entries.get(key)
            val = ""
            if isinstance(widget, DateEntry):
                try:
                    val = widget.get_date().strftime("%Y-%m-%d")
                except Exception:
                    val = ""
            else:
                val = widget.get().strip()

            if val == "":
                missing.append(key)

        if len(missing) < len(required):
            if not messagebox.askyesno("Discard changes?", "You have entered data. Discard changes?"):
                return

        try:
            self.popup.destroy()
        except Exception:
            pass

    def delete_account(self):
        confirm_popup = tk.Toplevel(self.parent)
        confirm_popup.title("Delete Account")
        confirm_popup.resizable(False, False)
        confirm_popup.configure(bg="white")

        # Center relative to dashboard window
        self.dashboard.window.update_idletasks()
        x = self.dashboard.window.winfo_rootx() + (self.dashboard.window.winfo_width() // 2) - 190
        y = self.dashboard.window.winfo_rooty() + (self.dashboard.window.winfo_height() // 2) - 110
        confirm_popup.geometry(f"380x260+{x}+{y}")

        box = CTkFrame(
            confirm_popup,
            fg_color="#ffffff",
            corner_radius=20,
            border_color="white",
            border_width=0
        )
        box.pack(fill="both", expand=True, padx=22, pady=22)

        CTkLabel(
            box,
            text="⚠️ Delete Account",
            font=("Segoe UI", 20, "bold"),
            text_color="#c1121f"
        ).pack(pady=(6, 8))

        CTkLabel(
            box,
            text="This action is permanent and cannot be undone.",
            font=("Segoe UI", 13),
            text_color="#444444",
            justify="center",
            wraplength=320,
        ).pack(pady=(0, 14))

        self.admin_entry = CTkEntry(
            box,
            width=260,
            height=38,
            corner_radius=12,
            show="*",
            placeholder_text="Admin Password"
        )
        self.admin_entry.pack(pady=(0, 18))

        btn_frame = CTkFrame(box, fg_color="transparent")
        btn_frame.pack(pady=6)

        def confirm_delete():
            if self.admin_entry.get().strip() != "admin":
                messagebox.showerror("Authentication Failed", "Incorrect Admin Password!")
                return

            confirm_popup.destroy()

            try:
                db = db_connect()
                cur = db.cursor()
                cur.execute("DELETE FROM users WHERE username=%s", (self.username,))
                db.commit()
                cur.close()
                db.close()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to delete account:\n{e}")
                return

            # Delete profile picture if exists
            photo_path = self.user_data.get("photo_path")
            if photo_path:
                try:
                    abs_path = photo_path if os.path.isabs(photo_path) else os.path.join(os.getcwd(), photo_path)
                    if os.path.exists(abs_path) and "placeholder_avatar.png" not in abs_path:
                        os.remove(abs_path)
                except Exception:
                    pass

            messagebox.showinfo("Account Deleted", "Account deleted successfully.")

            # Destroy the dashboard window and show login screen
            try:
                # Get reference to the main login screen
                login_screen = None
                if hasattr(self.dashboard, 'login_screen'):
                    login_screen = self.dashboard.login_screen

                # Destroy dashboard
                self.dashboard.window.destroy()

                # Show login screen
                if login_screen:
                    try:
                        # Reset login entries
                        if hasattr(login_screen, 'reset_login_entries'):
                            login_screen.reset_login_entries()

                        # Show login window
                        if hasattr(login_screen, 'Login') and login_screen.Login.winfo_exists():
                            login_screen.Login.deiconify()
                    except Exception as e:
                        print("Error showing login screen:", e)
            except Exception as e:
                print("Error during account deletion cleanup:", e)

        CTkButton(
            btn_frame,
            text="Delete",
            fg_color="#e63946",
            hover_color="#c1121f",
            text_color="white",
            width=145,
            height=40,
            corner_radius=14,
            command=confirm_delete
        ).grid(row=0, column=0, padx=8)

        CTkButton(
            btn_frame,
            text="Cancel",
            fg_color="#e5e5e5",
            hover_color="#d6d6d6",
            text_color="#333333",
            width=145,
            height=40,
            corner_radius=14,
            command=confirm_popup.destroy
        ).grid(row=0, column=1, padx=8)

        confirm_popup.grab_set()

    def _validate_name(self, value, field_name):
        if not re.fullmatch(r"[A-Za-z\s]*", value):
            messagebox.showwarning(
                "Invalid Input",
                f"{field_name} must contain letters only (no numbers or symbols)."
            )
            return False
        return True

    def _validate_contact_digits(self, value):
        # Extract digits from formatted string
        digits_only = re.sub(r"\D", "", value)

        # Remove country code if present
        if digits_only.startswith("63"):
            digits_only = digits_only[2:]

        # Check if we have exactly 10 digits
        if len(digits_only) != 10:
            messagebox.showwarning(
                "Invalid Contact Number",
                "Contact number must have exactly 10 digits after +63."
            )
            return False

        # Check if all characters are valid
        if not re.fullmatch(r"[0-9\s+_]*", value):
            messagebox.showwarning(
                "Invalid Contact Number",
                "Contact number must contain valid format: +63 XXX XXX XXXX"
            )
            return False
        return True

    def _init_contact_entry(self, entry, initial=""):
        entry.delete(0, "end")

        digits = []

        # preload existing value - handle both contactnumber and contact_number
        if initial:
            # Extract digits from the contact number
            nums = re.sub(r"\D", "", initial)
            if nums.startswith("63"):
                nums = nums[2:]
            digits.extend(list(nums[:10]))
        else:
            # Try to get from user_data if initial is empty
            contact_from_data = self.user_data.get("contact_number") or self.user_data.get("contactnumber") or ""
            if contact_from_data:
                nums = re.sub(r"\D", "", contact_from_data)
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
            # Set cursor to the end of the formatted string
            entry.icursor(len(formatted))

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

    def _validate_zip(self, value):
        if not value.isdigit():
            messagebox.showwarning(
                "Invalid ZIP Code",
                "ZIP Code must contain numbers only."
            )
            return False
        return True
