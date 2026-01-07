#------IMPORT PACKAGES-------#
import os, io, time, mysql.connector
import tkinter as Tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageDraw
from customtkinter import CTkFrame, CTkLabel, CTkButton, CTkEntry
import pywinstyles as winst


MAX_LEN = 16
#Establishes connection to MySQL database
def db_connect():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",        # set if you have a DB password
        database="clinic_dbs"
    )
#Keep the window on center when running
def center_window(window, width, height):

    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()

    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)

    window.geometry(f"{width}x{height}+{x}+{y}")
#Limits character length in entry fields
def limit_entry_length(entry, max_len=MAX_LEN):
    def enforce_limit(event=None):
        # Ignore placeholder text
        if getattr(entry, "_is_placeholder", False):
            return

        value = entry.get()
        if len(value) > max_len:
            entry.delete(max_len, Tk.END)

    # Covers typing, pasting, drag-drop
    entry.bind("<KeyRelease>", enforce_limit)
    entry.bind("<<Paste>>", enforce_limit)
# ---------- Avatar loader (circular) ----------
def load_user_avatar(photo_path_db, size=(150, 150)):
    """
    Load an image for avatar:
    1) If photo_path_db is a string and file exists -> use it.
    2) Else if Clinic_Photos/placeholder_avatar.png exists -> use it.
    3) Else if uploaded fallback path exists (from conversation) -> use it.
    4) Else generate a simple color placeholder.
    Return: an ImageTk.PhotoImage with circular mask applied.
    """
    def open_image_safe(path):
        try:
            return Image.open(path).convert("RGBA")
        except Exception:
            return None

    img = None

    # 1) DB path (string)
    if photo_path_db and isinstance(photo_path_db, str) and photo_path_db.strip() != "":
        candidate = photo_path_db
        # If the stored path is relative, make absolute relative to cwd
        if not os.path.isabs(candidate):
            candidate = os.path.join(os.getcwd(), photo_path_db)
        img = open_image_safe(candidate)

    # 2) Clinic_Photos placeholder
    if img is None and os.path.exists(PLACEHOLDER_FILENAME):
        img = open_image_safe(PLACEHOLDER_FILENAME)

    # 3) Uploaded fallback from conversation history
    if img is None and os.path.exists(UPLOADED_FALLBACK_PATH):
        img = open_image_safe(UPLOADED_FALLBACK_PATH)

    # 4) Generated placeholder
    if img is None:
        img = Image.new("RGBA", size, "#bcd4ff")

    # Resize & circular mask
    img = img.resize(size, Image.LANCZOS)
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size[0], size[1]), fill=255)
    out = Image.new("RGBA", size)
    out.paste(img, (0, 0), mask)
    return ImageTk.PhotoImage(out)
#Manages placeholder text in entry fields
def set_entry_placeholder(entry, placeholder, is_password=False, show_char="*"):
    """
    Set a visible placeholder in a Tk or CTkEntry.
    Placeholder and eye button operate independently:
    - Placeholder shows gray text and is never masked.
    - Eye button only toggles real input.
    """
    entry._is_placeholder = False  # Track if placeholder is active

    def reset_eye_button():
        if hasattr(entry, "_eye_button") and entry._eye_button is not None:
            try:
                entry._eye_button.configure(text="👁")
            except Exception:
                pass

    def show_placeholder():
        entry._is_placeholder = True
        entry.delete(0, Tk.END)
        entry.insert(0, placeholder)
        entry.configure(text_color="gray")
        if is_password:
            entry.configure(show="")  # show placeholder, not *
        reset_eye_button()

    def hide_placeholder():
        entry._is_placeholder = False
        entry.delete(0, Tk.END)
        entry.configure(text_color="black")
        if is_password:
            entry.configure(show=show_char)

    def on_focus_in(event):
        if entry._is_placeholder:
            hide_placeholder()

    def on_focus_out(event):
        if not entry.get():
            show_placeholder()

    # Apply placeholder initially if empty
    if not entry.get():
        show_placeholder()
    else:
        entry._is_placeholder = False
        if is_password:
            entry.configure(show=show_char)

    entry.bind("<FocusIn>", on_focus_in)
    entry.bind("<FocusOut>", on_focus_out)
# ---------- Database Initialization ----------
def initialize_databases():
    """Initialize all databases on startup"""
    try:
        from DBS import DatabaseSetup
        DatabaseSetup.initialize_all()
        print("Databases initialized successfully")
    except Exception as e:
        print(f"Database initialization error: {e}")

# If you use a Dashboard module, this will call it. If not present, the code safely falls back
try:
    from Dashboard import Dashboard
except Exception:
    Dashboard = None


# ---------- Configuration ----------
WindowSize = "800x650"
WindowTitle = "Clinical Record System"
PHOTO_DIR = "Clinic_Photos"
PLACEHOLDER_FILENAME = os.path.join(PHOTO_DIR, "placeholder_avatar.png")

# Developer-supplied uploaded image path (used as fallback placeholder if Clinic_Photos placeholder not found)
UPLOADED_FALLBACK_PATH = "/mnt/data/Screenshot 2025-11-23 151317.png"

# LoginScreen (main UI)------

class LoginScreen:
    def __init__(self) -> None:
        # Ensure the photo directory exists
        if not os.path.exists(PHOTO_DIR):
            os.makedirs(PHOTO_DIR, exist_ok=True)

        self.Login = Tk.Tk()
        self.Login.protocol("WM_DELETE_WINDOW", self.quit_program)
        self.Login.withdraw()  # hide first
        self.Login.title(WindowTitle)
        self.Login.resizable(False, False)

        center_window(self.Login, 800, 650)

        # ---- CACHE BACKGROUND IMAGE ONCE ----
        try:
            bg_path = os.path.join(PHOTO_DIR, "BG_Clinic.jpg")
            if os.path.exists(bg_path):
                _img = Image.open(bg_path).resize((800, 650), Image.LANCZOS)
            else:
                raise FileNotFoundError
        except Exception:
            _img = Image.new("RGB", (800, 650), "#e5f6fe")

        self._cached_bg = ImageTk.PhotoImage(_img)


        # Background image if available
        try:
            bg_full = os.path.join(PHOTO_DIR, "BG_Clinic.jpg")
            if os.path.exists(bg_full):
                self.img = Image.open(bg_full).resize((800, 650), Image.LANCZOS)
            else:
                raise FileNotFoundError
        except Exception:
            self.img = Image.new("RGB", (800, 650), "#e5f6fe")

        self.photo = ImageTk.PhotoImage(self.img)
        self.bg_label = Tk.Label(self.Login, image=self.photo)
        self.bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.Login.deiconify()

        # Place entries directly on self.Login
        entry_x = 400  # center of window (width/2)
        username_y = 250
        password_y = 310
        login_btn_y = 370
        register_y = 420

        # Username Entry
        if CTkEntry is not None:
            self.Username = CTkEntry(self.Login, width=300, height=40, corner_radius=12, bg_color="#F8F8F8",
                                     fg_color="white", text_color="black")
        else:
            self.Username = Tk.Entry(self.Login, width=40)
        self.Username.place(x=entry_x, y=username_y, anchor="center")
        limit_entry_length(self.Username)


        # Password Entry
        if CTkEntry is not None:
            self.Password = CTkEntry(self.Login, width=300, height=40, corner_radius=12,bg_color="#F8F8F8",
                                     fg_color="white", text_color="black")
        else:
            self.Password = Tk.Entry(self.Login, width=40)
        self.Password.place(x=entry_x, y=password_y, anchor="center")
        limit_entry_length(self.Password)

        # Apply placeholders
        winst.set_opacity(self.Username, color="#F8F8F8")
        winst.set_opacity(self.Password, color="#F8F8F8")
        set_entry_placeholder(self.Username, "Enter your username", is_password=False)
        set_entry_placeholder(self.Password, "Enter your password", is_password=True, show_char="*")

        # Eye Button for password toggle
        if CTkButton is not None:
            self.show_pass_btn = CTkButton(
                self.Login,
                text="👁",
                width=35,
                height=35,
                bg_color="white",
                fg_color="white",
                hover_color="#e6e6e6",
                text_color="gray",
                command=self.toggle_password
            )
            winst.set_opacity(self.show_pass_btn, color="white")
            self.show_pass_btn.place(in_=self.Password, relx=0.95, rely=0.5, anchor="e")
            self.Password._eye_button = self.show_pass_btn

        # Login Button
        if CTkButton is not None:
            self.login_btn = CTkButton(
                self.Login,
                text="LOGIN",
                width=300,
                height=40,
                corner_radius=12,
                fg_color="#4f81c7",
                hover_color="#3465a4",
                bg_color= "white",
                text_color="white",
                command=self.authorization
            )
            winst.set_opacity(self.login_btn, color="white")
        else:
            self.login_btn = Tk.Button(self.Login, text="LOGIN", bg="#4f81c7", fg="white", width=40,
                                       command=self.authorization)
        self.login_btn.place(x=entry_x, y=login_btn_y, anchor="center")

        # Register link
        if CTkLabel is not None:
            self.register_link = CTkLabel(
                self.Login,
                text="Don't have an account yet? Sign up",
                bg_color= "white",
                fg_color="transparent",
                text_color="black",
                cursor="hand2",
                font=("Helvetica", 13, "underline", "bold"),
            )
            winst.set_opacity(self.register_link, color= "white")
        else:
            self.register_link = Tk.Label(self.Login, text="Don't have an account yet? Sign up",
                                          fg="black", bg="#e5f6fe", cursor="hand2")
        self.register_link.place(x=entry_x, y=register_y, anchor="center")
        self.register_link.bind("<Button-1>", lambda e: self.createAccount())


        # store resize
        self._resize_enabled = False

        self.Login.mainloop()

    # Registration flow------
    def createAccount(self):
        self.Login.withdraw()
        self.register = Tk.Toplevel(self.Login)
        self.register.protocol("WM_DELETE_WINDOW", self.quit_program)  # terminate when clicking X
        self.register.title("Create Account")
        center_window(self.register, 800, 650)
        self.register.resizable(False, False)
        self.register.configure(bg="white")

        # Background
        try:
            self.reg_img = Image.open(os.path.join(PHOTO_DIR, "BG_Clinic.jpg"))
        except Exception:
            self.reg_img = Image.new("RGB", (800, 650), color="#e5f6fe")

        self.reg_photo = ImageTk.PhotoImage(self.reg_img.resize((800, 650), Image.LANCZOS))
        self.reg_bg = Tk.Label(self.register, image=self.reg_photo)
        self.reg_bg.place(relx=0, rely=0, relwidth=1, relheight=1)

        self._reg_resize_enabled = False

        # Frame
        self.reg_frame = Tk.Frame(self.register, bg="#F8F8F8")
        self.reg_frame.place(relx=0.5, rely=.55, anchor="center")
        winst.set_opacity(self.reg_frame, color="#F8F8F8")
        # Username
        if CTkEntry is not None:
            self.reg_user = CTkEntry(self.reg_frame, width=300, height=40, corner_radius=12,
                                     fg_color="white", text_color="black", placeholder_text="New Username")
        else:
            self.reg_user = Tk.Entry(self.reg_frame, width=40)
        self.reg_user.pack(pady=5)
        limit_entry_length(self.reg_user)


        # Username criteria
        self.username_criteria_frame = Tk.Frame(self.reg_frame, bg="#F8F8F8")
        self.username_criteria_frame.pack(pady=(2, 10), anchor="w")

        self.username_circle_canvas = Tk.Canvas(self.username_criteria_frame, width=12, height=12, bg="#F8F8F8",
                                                highlightthickness=0)
        self.username_circle_canvas.create_oval(0, 0, 12, 12, fill="red")
        self.username_circle_canvas.pack(side="left", padx=(0, 5))

        self.username_label = Tk.Label(self.username_criteria_frame, text="At least 5 characters",
                                       bg="#F8F8F8", fg="black")
        self.username_label.pack(side="left")


        self.reg_user.bind("<KeyRelease>", self.validate_reg_acc)

        # Password
        if CTkEntry is not None:
            self.reg_pass = CTkEntry(
                self.reg_frame, width=300, height=40, corner_radius=12,
                fg_color="white", text_color="black"
            )

        else:
            self.reg_pass = Tk.Entry(self.reg_frame, width=40, show="*")
        self.reg_pass.pack(pady=5)
        limit_entry_length(self.reg_pass)

        # Apply placeholder for registration password
        set_entry_placeholder(
            self.reg_pass,
            "New Password",
            is_password=True,
            show_char="*"
        )

        # Eye Button for registration password
        if CTkButton is not None:
            self.reg_eye_btn = CTkButton(
                self.reg_frame,
                text="👁",
                width=35,
                height=35,
                corner_radius=12,
                bg_color="#F8F8F8",
                fg_color="white",
                hover_color="#e6e6e6",
                text_color="gray",
                command=self.toggle_reg_password
            )
            winst.set_opacity(self.reg_eye_btn, color="#F8F8F8")
            self.reg_eye_btn.place(in_=self.reg_pass, relx=0.95, rely=0.5, anchor="e")
            self.reg_pass._eye_button = self.reg_eye_btn

        # -------------------------------
        # Password Criteria Indicators
        # -------------------------------
        self.pass_criteria_frame = Tk.Frame(self.reg_frame, bg="#F8F8F8", )
        self.pass_criteria_frame.pack(pady=(5, 10), anchor="w")

        self.criteria_circles = {}
        criteria_texts = [
            "At least 8 characters",
            "At least 1 capital letter (A-Z)",
            "At least 1 number (0-9)",
            "At least 1 special character (! ? # _ / \\)"
        ]

        circle_size = 12  # diameter of circle
        winst.set_opacity(self.pass_criteria_frame, color="#F8F8F8")

        for text in criteria_texts:
            frame = Tk.Frame(self.pass_criteria_frame, bg="#F8F8F8")
            frame.pack(anchor="w", pady=2)

            canvas = Tk.Canvas(frame, width=circle_size, height=circle_size, bg="#F8F8F8", highlightthickness=0)
            canvas.create_oval(0, 0, circle_size, circle_size, fill="red")  # default red
            canvas.pack(side="left", padx=(0, 5))

            label = Tk.Label(frame, text=text, bg="#F8F8F8", fg="black")
            label.pack(side="left")

            self.criteria_circles[text] = canvas

        # Bind validation to password input
        self.reg_pass.bind("<KeyRelease>", self.validate_reg_acc)

        # -------------------------------
        # CREATE & CANCEL Buttons
        # -------------------------------
        if CTkButton is not None:
            self.create_btn = CTkButton(self.reg_frame, text="CREATE", width=300, height=40, corner_radius=12,
                                        fg_color="#4f81c7", hover_color="#3465a4", text_color="white",
                                        command=self.confirmAdmin)
            self.cancel_btn = CTkButton(self.reg_frame, text="CANCEL", width=300, height=40, corner_radius=12,
                                        fg_color="#ff4d4d", hover_color="#ff6666", text_color="white",
                                        command=self.backToLogin)

        else:
            self.create_btn = Tk.Button(self.reg_frame, text="CREATE", bg="#4f81c7", fg="white",
                                        command=self.confirmAdmin, state="disabled", width=40)
            self.cancel_btn = Tk.Button(self.reg_frame, text="CANCEL", bg="#ff4d4d", fg="white",
                                        command=self.backToLogin, width=40)

        self.create_btn.pack(pady=(10, 5))
        self.cancel_btn.pack(pady=5)
    #VALIDATE_REG_PASS-------
    def validate_reg_acc(self, event=None):
        username = self.reg_user.get()
        password = self.reg_pass.get()

        # Ignore placeholder
        if getattr(self.reg_user, "_is_placeholder", False):
            username = ""
        if getattr(self.reg_pass, "_is_placeholder", False):
            password = ""

        # --- Username rule ---
        username_valid = 5 <= len(username) <= 16

        self.username_circle_canvas.itemconfig(1, fill="green" if username_valid else "red")

        # --- Password rules ---
        allowed_specials = "!?#_/\\"
        rules = {
            "At least 8 characters": 8 <= len(password) <= 16,
            "At least 1 capital letter (A-Z)": any(c.isupper() for c in password),
            "At least 1 number (0-9)": any(c.isdigit() for c in password),
            "At least 1 special character (! ? # _ / \\)": any(c in allowed_specials for c in password)
        }

        # Update password criteria colors
        for text, passed in rules.items():
            color = "green" if passed else "red"
            self.criteria_circles[text].itemconfig(1, fill=color)

        all_passed = username_valid and all(rules.values())

        # Check for invalid special characters
        invalid_specials = [c for c in password if not c.isalnum() and c not in allowed_specials]

        # Configure CREATE button
        def check_before_create():
            if invalid_specials:
                messagebox.showwarning(
                    "Warning",
                    "Please only use the given special characters (! ? # _ / \\)"
                )
            elif not all_passed:
                messagebox.showwarning("Warning", "Username or Password criteria not met!")
            else:
                self.confirmAdmin()

        self.create_btn.configure(command=check_before_create)
    # Authentication-------
    def authorization(self):
        # get raw values
        try:
            username = self.Username.get().strip()
        except Exception:
            username = ""
        try:
            password = self.Password.get().strip()
        except Exception:
            password = ""
        if username == "" or password == "":
            messagebox.showwarning("Login Failed", "Enter Correct Username and Password")
            return

        try:
            db = db_connect()
            cursor = db.cursor(dictionary=True)
            # For case-sensitive comparison
            cursor.execute("SELECT * FROM users WHERE BINARY username = %s AND BINARY password = %s",
                           (username, password))

            result = cursor.fetchone()
            cursor.close()
            db.close()
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        if result:
            messagebox.showinfo("", "Successfully Logged In!")
            last_name = (result.get("last_name") or "").strip()
            full_name_db = (result.get("full_name") or "").strip()
            first_name = (result.get("first_name") or "").strip()

            if last_name:
                welcome_name = last_name
            elif full_name_db:
                # take last token
                welcome_name = full_name_db.split()[-1]
            elif first_name:
                welcome_name = first_name
            else:
                welcome_name = "USER"

            photo_path = result.get("photo_path")

            # hide login and show welcome
            try:
                self.Login.withdraw()
            except Exception:
                pass
            self.openWelcomeWindow(welcome_name, photo_path)
        else:
            messagebox.showwarning("", "LOGIN FAILED!\nEnter Correct Username and Password")
    # Admin confirmation for account creation
    def confirmAdmin(self):
        # Get username/password safely
        try:
            username = self.reg_user.get().strip()
        except Exception:
            username = ""

        try:
            password = self.reg_pass.get().strip()
        except Exception:
            password = ""

        if not username or not password:
            messagebox.showerror("Error", "Please fill out all fields first!")
            return

        confirm_popup = Tk.Toplevel(self.register)
        confirm_popup.title("Admin Confirmation")
        confirm_popup.resizable(False, False)
        confirm_popup.configure(bg="white")

        # ---- Center on register window ----
        self.register.update_idletasks()
        x = self.register.winfo_rootx() + (self.register.winfo_width() // 2) - 190
        y = self.register.winfo_rooty() + (self.register.winfo_height() // 2) - 110
        confirm_popup.geometry(f"380x240+{x}+{y}")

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
            text="🔐 Admin Confirmation",
            font=("Segoe UI", 20, "bold"),
            text_color="#1b3a57"
        ).pack(pady=(6, 8))

        CTkLabel(
            box,
            text="Enter the admin password to create this account.",
            font=("Segoe UI", 13),
            text_color="#444444",
            justify="center",
            wraplength=320
        ).pack(pady=(0, 16))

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

        def confirm_create():
            if self.admin_entry.get().strip() != "admin":
                messagebox.showerror("Authentication Failed", "Incorrect Admin Password!")
                return

            confirm_popup.destroy()
            self.saveAccount(username, password)

        CTkButton(
            btn_frame,
            text="Confirm",
            fg_color="#4e8cff",
            hover_color="#3b73d9",
            text_color="white",
            width=145,
            height=40,
            corner_radius=14,
            command=confirm_create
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
    #Saves new account to database
    def saveAccount(self, username, password):

        try:
            db = db_connect()
            cursor = db.cursor()

            # Strip leading and trailing spaces from the username
            username = username.strip()
            password = password.strip()

            # Ensure case-sensitive comparison
            cursor.execute("SELECT * FROM users WHERE BINARY username = %s", (username,))

            # Check if username already exists
            result = cursor.fetchone()
            if result:
                messagebox.showerror("Error", "Username already exists!")
                cursor.close()
                db.close()
                return

            # Proceed to insert new user if username does not exist
            cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
            db.commit()

            cursor.close()
            db.close()

            messagebox.showinfo("Success", "Account Created!")
            self.backToLogin()

        except mysql.connector.IntegrityError:
            messagebox.showerror("Error", "Username already exists!")
        except Exception as e:
            messagebox.showerror("Error", str(e))
    #Toggles password visibility in login
    def toggle_password(self):
        try:
            # Only toggle if user has typed something
            if getattr(self.Password, "_is_placeholder", True):
                return  # do nothing
            current_show = self.Password.cget("show")
            if current_show == "*":
                self.Password.configure(show="")
                if hasattr(self, "show_pass_btn"):
                    self.show_pass_btn.configure(text="👁‍🗨")
            else:
                self.Password.configure(show="*")
                if hasattr(self, "show_pass_btn"):
                    self.show_pass_btn.configure(text="👁")
        except Exception:
            pass
    #Toggles password visibility in registration
    def toggle_reg_password(self):
        try:
            # Do not toggle if placeholder is active
            if getattr(self.reg_pass, "_is_placeholder", True):
                return

            current_show = self.reg_pass.cget("show")
            if current_show == "*":
                self.reg_pass.configure(show="")
                if hasattr(self, "reg_eye_btn"):
                    self.reg_eye_btn.configure(text="👁‍🗨")
            else:
                self.reg_pass.configure(show="*")
                if hasattr(self, "reg_eye_btn"):
                    self.reg_eye_btn.configure(text="👁")
        except Exception:
            pass
    #Safely exits the application
    def quit_program(self):
        try:
            self.Login.destroy()  # destroy main window
        except Exception:
            pass
        finally:
            import sys
            sys.exit()  # terminate program completely
    #RETURN TO LOGIN FROM REGISTER -----
    def backToLogin(self):
        # Destroy registration window
        try:
            if hasattr(self, "register") and self.register.winfo_exists():
                self.register.destroy()
        except Exception:
            pass

        # Show login window
        self.Login.deiconify()

        # --- Reset username entry ---
        try:
            self.Username.delete(0, Tk.END)  # clear any user input
            self.Username._is_placeholder = False  # reset flag
            set_entry_placeholder(self.Username, "Enter your username", is_password=False)
        except Exception:
            pass

        # --- Reset password entry ---
        try:
            self.Password.delete(0, Tk.END)  # clear any user input
            self.Password._is_placeholder = False  # reset flag
            set_entry_placeholder(self.Password, "Enter your password", is_password=True, show_char="*")

            # Reset eye button icon if exists
            if hasattr(self.Password, "_eye_button") and self.Password._eye_button is not None:
                self.Password._eye_button.configure(text="👁")
        except Exception:
            pass
    # Welcome window------
    def openWelcomeWindow(self, full_name, photo_path_db):
        # full_name argument expected to be last name or "USER"
        self.full_name = (full_name.split()[-1].upper()) if full_name else "USER"

        self.welcome_window = Tk.Toplevel()
        self.welcome_window.title("WELCOME")
        center_window(self.welcome_window, 800, 650)
        self.welcome_window.resizable(False, False)

        # Background
        try:
            bg_img = Image.open(os.path.join(PHOTO_DIR, "BG_Clinic.jpg"))
        except Exception:
            bg_img = Image.new("RGB", (800, 650), color="#e5f6fe")

        self.bg_photo = ImageTk.PhotoImage(bg_img.resize((800, 650)))
        self.bg_label = Tk.Label(self.welcome_window, image=self.bg_photo)
        self.bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)

        # Center frame
        frame = Tk.Frame(self.welcome_window, bg="#F8F8F8")
        winst.set_opacity(frame, color="#F8F8F8")
        frame.place(relx=0.5, rely=0.5, anchor="center")

        # AUTO-CIRCLE AVATAR
        avatar_imgtk = load_user_avatar(photo_path_db, size=(150, 150))
        avatar_label = Tk.Label(frame, image=avatar_imgtk, bg="#F8F8F8")

        avatar_label.image = avatar_imgtk
        avatar_label.pack(pady=10)

        # FULL NAME display
        welcome_label = Tk.Label(
            frame,
            text=f"WELCOME {self.full_name}!",
            font=("Arial", 24, "bold"),
            bg="#F8F8F8",
            fg= None
        )

        welcome_label.pack(pady=10)

        self.opened = False
        self.welcome_window.after(1500, self.proceed_dashboard)
        self.welcome_window.bind("<Button-1>", lambda e: self.proceed_dashboard())
    #Transitions from welcome to dashboard
    def proceed_dashboard(self):
        if not self.opened:
            self.opened = True
            try:
                self.welcome_window.destroy()
            except Exception:
                pass

            if Dashboard:
                try:
                    # Hide login window instead of destroying
                    self.Login.withdraw()
                    # Pass the login window reference to Dashboard so logout can show login again if needed
                    Dashboard(self.Username.get(), login_screen=self)
                except Exception as e:
                    print("Dashboard failed:", e)
                    try:
                        self.Login.deiconify()
                    except Exception:
                        pass
    #Resets login fields to initial state
    def reset_login_entries(self):
        """Clear username and password fields and restore placeholders properly."""
        try:
            # Username
            self.Username.delete(0, Tk.END)
            self.Username._is_placeholder = False
            set_entry_placeholder(
                self.Username,
                "Enter your username",
                is_password=False
            )

            # Password
            self.Password.delete(0, Tk.END)
            self.Password._is_placeholder = False
            set_entry_placeholder(
                self.Password,
                "Enter your password",
                is_password=True,
                show_char="*"
            )

            # Reset eye icon if exists
            if hasattr(self.Password, "_eye_button"):
                self.Password._eye_button.configure(text="👁")

        except Exception as e:
            print("Reset login entries failed:", e)

# ---------- Main Entry Point ----------
if __name__ == "__main__":
    # Initialize databases first
    initialize_databases()

    # Start the application
    LoginScreen()
