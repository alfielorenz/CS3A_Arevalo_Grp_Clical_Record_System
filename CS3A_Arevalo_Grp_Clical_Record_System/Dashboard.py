import tkinter as Tk
from customtkinter import CTkFrame, CTkLabel, CTkButton
from AccountTab import AccountModule
from ConsultationTab import ConsultationLog
from MedFileTab import MedicalFileTab
from Login import LoginScreen

class Dashboard:

    def __init__(self, username, login_screen=None):
        self.username = username
        self.login_screen = login_screen  # reference to LoginScreen

        self.window = Tk.Toplevel()
        self.window.protocol("WM_DELETE_WINDOW", self.quit_program)
        self.window.title("Clinical Record System - Dashboard")
        self.window.resizable(False, False)
        self.window.config(bg="#e8f3ff")

        # Desired window size
        win_width = 1100
        win_height = 650

        # Get screen width and height
        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()

        # Calculate x and y for centering
        x = (screen_width // 2) - (win_width // 2)
        y = (screen_height // 2) - (win_height // 2)

        # Set geometry with center position
        self.window.geometry(f"{win_width}x{win_height}+{x}+{y}")

        # TOP BAR
        self.topbar = CTkFrame(
            self.window,
            fg_color="#cfe4ff",
            width=1100,
            height=70,
            corner_radius=0,
            border_color="#9ac2ff",
            border_width=1
        )
        self.topbar.place(x=0, y=0)

        self.title_label = CTkLabel(
            self.topbar,
            text="Clinical Record System",
            text_color="#023e8a",
            fg_color="transparent",
            font=("Segoe UI", 26, "bold")
        )
        self.title_label.place(x=50, y=18)

        # SIDEBAR
        self.sidebar = CTkFrame(
            self.window,
            fg_color="#e0efff",
            width=250,
            height=560,
            corner_radius=10,
            border_color="#9ac2ff",
            border_width=1
        )
        self.sidebar.place(x=20, y=90)

        CTkLabel(
            self.sidebar,
            text="MENU",
            text_color="#023e8a",
            font=("Segoe UI", 20, "bold"),
            fg_color="transparent"
        ).pack(pady=(20, 10))

        # Store buttons for active state management
        self.sidebar_buttons = {}

        # Create buttons and store references
        self.btn_consult = self.create_sidebar_button("Medical Consultation", "consultation")
        self.btn_file = self.create_sidebar_button("Medical File", "files")
        self.btn_analysis = self.create_sidebar_button("Analysis and Report", "analysis")
        self.btn_account = self.create_sidebar_button("Account", "account")

        # Logout button
        self.logout_btn = CTkButton(
            self.sidebar,
            text="Logout",
            fg_color="#ff4d4d",
            text_color="white",
            hover_color="#ff6666",
            corner_radius=10,
            width=200,
            height=45,
            command=self.logout
        )
        self.logout_btn.pack(side="bottom", pady=20)

        # MAIN CONTENT AREA
        self.main_frame = CTkFrame(
            self.window,
            fg_color="white",
            corner_radius=10,
            border_color="#9ac2ff",
            border_width=1,
            width=800,
            height=540
        )
        self.main_frame.place(x=290, y=90)

        # Initialize with "consultation" tab
        self.current_active_button = None
        self.switch_frame("consultation")

    def create_sidebar_button(self, text, tab_name):
        def on_enter(e):
            btn.configure(fg_color="#d7eaff")  # hover color

        def on_leave(e):
            if self.current_active_button != btn:
                btn.configure(fg_color="#ffffff")  # default color

        def on_click():
            self.switch_frame(tab_name)
            self.set_active_button(tab_name)

        btn = CTkButton(
            self.sidebar,
            text=text,
            fg_color="#ffffff",
            text_color="#023e8a",
            hover_color="#d7eaff",
            border_color="#023e8a",
            border_width=3,
            corner_radius=10,
            width=200,
            height=45,
            command=on_click
        )
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        btn.pack(pady=10)

        # Store reference for active state management
        self.sidebar_buttons[tab_name] = btn
        return btn

    def set_active_button(self, tab_name):
        # Reset previous active button style
        if self.current_active_button:
            self.current_active_button.configure(fg_color="#ffffff")
        # Set new active button style
        btn = self.sidebar_buttons.get(tab_name)
        if btn:
            btn.configure(fg_color="#b0d0f0")  # active color
            self.current_active_button = btn

    def switch_frame(self, tab):
        # Clear current content
        for widget in self.main_frame.winfo_children():
            try:
                widget.destroy()
            except:
                pass
        self.window.update_idletasks()

        # Set active button style
        self.set_active_button(tab)

        if tab == "account":
            from AccountTab import AccountModule
            AccountModule(self.main_frame, self.username, dashboard=self)
            return
        if tab == "analysis":
            from AnalyticsTab import AnalyticsTab
            AnalyticsTab(self.main_frame, current_user=self.username)
            return
        if tab == "consultation":
            ConsultationLog(self.main_frame, current_user=self.username)
            return
        if tab == "files":
            MedicalFileTab(self.main_frame)
            return



    # ------------------- LOGOUT ------------------- #
    def logout(self):
        confirm_popup = Tk.Toplevel(self.window)
        confirm_popup.title("Logout")
        confirm_popup.resizable(False, False)
        confirm_popup.configure(bg="white")

        # Center relative to dashboard window
        self.window.update_idletasks()
        x = self.window.winfo_rootx() + (self.window.winfo_width() // 2) - 190
        y = self.window.winfo_rooty() + (self.window.winfo_height() // 2) - 110
        confirm_popup.geometry(f"380x220+{x}+{y}")

        box = CTkFrame(confirm_popup, fg_color="white", corner_radius=16)
        box.pack(fill="both", expand=True, padx=20, pady=20)

        CTkLabel(
            box,
            text="Logout",
            font=("Segoe UI", 18, "bold"),
            text_color="#1b3a57"
        ).pack(pady=(5, 6))

        CTkLabel(
            box,
            text="Are you sure you want to logout?",
            font=("Segoe UI", 13),
            text_color="#333333",
            wraplength=320,
            justify="center"
        ).pack(pady=(0, 16))

        btn_frame = CTkFrame(box, fg_color="white")
        btn_frame.pack(pady=5)

        def confirm_logout():
            confirm_popup.destroy()

            # ----- EXISTING LOGOUT LOGIC -----
            if self.login_screen:
                try:
                    self.login_screen.reset_login_entries()
                    self.login_screen.Login.deiconify()
                except Exception as e:
                    print("Logout: Failed to reset login screen:", e)

            try:
                self.window.destroy()
            except Exception as e:
                print("Logout: Failed to destroy dashboard window:", e)

        CTkButton(
            btn_frame,
            text="Logout",
            fg_color="#ff4d4d",
            hover_color="#d93636",
            text_color="white",
            width=140,
            height=38,
            corner_radius=10,
            command=confirm_logout
        ).grid(row=0, column=0, padx=8)

        CTkButton(
            btn_frame,
            text="Cancel",
            fg_color="#9e9e9e",
            hover_color="#7e7e7e",
            text_color="white",
            width=140,
            height=38,
            corner_radius=10,
            command=confirm_popup.destroy
        ).grid(row=0, column=1, padx=8)

        confirm_popup.grab_set()

    def quit_program(self):
        try:
            self.window.destroy()  # destroy main window
        except Exception:
            pass
        finally:
            import sys
            sys.exit()  # terminate program completely