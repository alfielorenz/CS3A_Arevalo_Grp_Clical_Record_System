# AnalyticsTab.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, date, timedelta
import mysql.connector
from customtkinter import (
    CTkFrame, CTkLabel, CTkButton, CTkOptionMenu,
    CTkScrollableFrame
)
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
from matplotlib import cm
import threading
import numpy as np
from matplotlib.ticker import MaxNLocator

# ---------- DB CONFIG ----------
DB_CONFIG = dict(
    host="localhost",
    user="root",
    password="",
    database="clinic_dbs"
)


def db_connect():
    return mysql.connector.connect(**DB_CONFIG)


class AnalyticsTab(CTkFrame):
    def __init__(self, parent, current_user="", controller=None):
        super().__init__(parent, fg_color="white")
        self.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.raw_current_user = (current_user or "").strip()
        self.current_user = self.raw_current_user

        # Store matplotlib figures to prevent memory leaks
        self.figures = []
        self.canvases = []

        # Flag to track if tab is visible
        self.is_visible = True

        # ---------- TOP BAR ----------
        top = CTkFrame(self, fg_color="#f8fafc", height=60)
        top.pack(fill="x", padx=20, pady=(15, 10))

        CTkLabel(top, text="Analytics Dashboard", font=("Segoe UI", 22, "bold"),
                 text_color="#1e40af").pack(side="left", padx=10)

        # Loading indicator
        self.loading_label = CTkLabel(top, text="", font=("Segoe UI", 12),
                                      text_color="#64748b")
        self.loading_label.pack(side="left", padx=(20, 0))

        # ---------- FILTER CONTROLS ----------
        self.filter_frame = CTkFrame(self, fg_color="#f1f5f9", height=50)
        self.filter_frame.pack(fill="x", padx=20, pady=(0, 15))

        # Time period filter
        CTkLabel(self.filter_frame, text="Time Period:", text_color="#334155",
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=(15, 5))
        self.period_var = tk.StringVar(value="Today")
        self.period_menu = CTkOptionMenu(
            self.filter_frame,
            values=["Today", "Last 7 Days", "Monthly", "Quarterly", "Yearly"],
            variable=self.period_var,
            command=self._schedule_update,
            fg_color="white",
            button_color="#3b82f6",
            button_hover_color="#2563eb",
            width=120
        )
        self.period_menu.pack(side="left", padx=5)

        # Chart type filter
        CTkLabel(self.filter_frame, text="Chart Type:", text_color="#334155",
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=(20, 5))

        self.chart_var = tk.StringVar(value="Bar Chart")
        self.chart_menu = CTkOptionMenu(
            self.filter_frame,
            values=["Bar Chart", "Line Chart", "Pie Chart"],
            variable=self.chart_var,
            command=self._schedule_update,
            fg_color="white",
            button_color="#3b82f6",
            button_hover_color="#2563eb",
            width=120)
        self.chart_menu.pack(side="left", padx=5)

        # Refresh button
        refresh_btn = CTkButton(
            self.filter_frame,
            text="Refresh",
            width=100,
            height=32,
            command=self._schedule_update,
            fg_color="#3b82f6",
            hover_color="#2563eb",
            font=("Segoe UI", 11, "bold")
        )
        refresh_btn.pack(side="right", padx=(0, 15))

        # ---------- CHARTS CONTAINER ----------
        self.charts_container = CTkScrollableFrame(self, fg_color="white")
        self.charts_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        # Placeholder for loading
        self.placeholder_label = CTkLabel(
            self.charts_container,
            text="Loading analytics data...",
            font=("Segoe UI", 14),
            text_color="#64748b"
        )
        self.placeholder_label.pack(pady=100)

        # Start loading data in background thread
        self._schedule_update()

    def _schedule_update(self, *args):
        """Schedule analytics update in background thread"""
        if not self.is_visible:
            return

        self.loading_label.configure(text="Loading...")
        # Clear placeholder
        try:
            self.placeholder_label.pack_forget()
        except:
            pass

        # Run in background thread
        thread = threading.Thread(target=self._update_analytics_thread, daemon=True)
        thread.start()

    def _update_analytics_thread(self):
        """Background thread for updating analytics"""
        # Fetch data first
        data = self._fetch_all_data()

        # Update UI in main thread
        self.after(0, lambda: self._update_ui_with_data(data))

    def _fetch_all_data(self):
        """Fetch all analytics data"""
        try:
            return {
                'total_consultations': self._get_total_consultations(),
                'avg_daily': self._get_avg_daily_consultations(),
                'common_diagnosis': self._get_most_common_diagnosis(),
                'trends': self._get_consultation_trends(),
                'diagnosis_breakdown': self._get_diagnosis_breakdown(),
                'sex_distribution': self._get_sex_distribution(),
                'age_distribution': self._get_age_distribution()
            }
        except Exception as e:
            print(f"Error fetching analytics data: {e}")
            return None

    def _update_ui_with_data(self, data):
        """Update UI with fetched data"""
        if not self.is_visible:
            return

        self.loading_label.configure(text="")

        if data is None:
            CTkLabel(
                self.charts_container,
                text="Error loading analytics data",
                font=("Segoe UI", 14),
                text_color="#ef4444"
            ).pack(pady=100)
            return

        # Clear old figures
        self._clear_old_figures()

        # Clear container
        for widget in self.charts_container.winfo_children():
            widget.destroy()

        # Build dashboard with actual data
        self._build_dashboard_with_data(data)

    def _clear_old_figures(self):
        """Properly destroy old matplotlib figures"""
        for canvas in self.canvases:
            try:
                canvas.get_tk_widget().destroy()
            except:
                pass
        self.canvases.clear()

        for fig in self.figures:
            try:
                plt.close(fig)
            except:
                pass
        self.figures.clear()

    def _build_dashboard_with_data(self, data):
        """Build dashboard with actual data"""
        # Create summary cards
        self._create_summary_cards(data)

        # Create charts based on selected type
        chart_type = self.chart_var.get()

        # Create a grid-like layout for charts
        charts_grid = CTkFrame(self.charts_container, fg_color="white")
        charts_grid.pack(fill="both", expand=True, padx=5, pady=5)

        # Configure grid weights for responsive layout
        charts_grid.grid_columnconfigure(0, weight=1)
        charts_grid.grid_columnconfigure(1, weight=1)
        charts_grid.grid_rowconfigure(0, weight=1)
        charts_grid.grid_rowconfigure(1, weight=1)

        # Create charts in grid positions
        if chart_type == "Bar Chart":
            self._create_bar_charts_grid(data, charts_grid)
        elif chart_type == "Line Chart":
            self._create_line_charts_grid(data, charts_grid)
        elif chart_type == "Pie Chart":
            self._create_pie_charts_grid(data, charts_grid)
        elif chart_type == "Area Chart":
            self._create_area_charts_grid(data, charts_grid)

    def _create_summary_cards(self, data):
        """Create modern summary cards at the top"""
        cards_frame = CTkFrame(self.charts_container, fg_color="white")
        cards_frame.pack(fill="x", pady=(0, 20))

        # Card colors with gradient effect
        card_colors = [
            ("#3b82f6", "#60a5fa"),  # Blue gradient
            ("#8b5cf6", "#a78bfa"),  # Purple gradient
            ("#10b981", "#34d399"),  # Green gradient
        ]

        # Card 1: Total Consultations
        card1 = CTkFrame(cards_frame, fg_color=card_colors[0][0], corner_radius=16, height=120)
        card1.pack(side="left", fill="x", expand=True, padx=8)

        # Gradient effect
        inner1 = CTkFrame(card1, fg_color=card_colors[0][1], corner_radius=12)
        inner1.place(relx=0.02, rely=0.02, relwidth=0.96, relheight=0.96)

        CTkLabel(
            inner1,
            text="Total Consultations",
            font=("Segoe UI", 13, "bold"),
            text_color="white"
        ).pack(anchor="w", padx=15, pady=(12, 5))

        CTkLabel(
            inner1,
            text=str(data['total_consultations']),
            font=("Segoe UI", 28, "bold"),
            text_color="white"
        ).pack(anchor="w", padx=15, pady=(0, 8))

        CTkLabel(
            inner1,
            text=f"Period: {self.period_var.get()}",
            font=("Segoe UI", 10),
            text_color="#e0f2fe"
        ).pack(anchor="w", padx=15)

        # Card 2: Average Daily
        card2 = CTkFrame(cards_frame, fg_color=card_colors[1][0], corner_radius=16, height=120)
        card2.pack(side="left", fill="x", expand=True, padx=8)

        inner2 = CTkFrame(card2, fg_color=card_colors[1][1], corner_radius=12)
        inner2.place(relx=0.02, rely=0.02, relwidth=0.96, relheight=0.96)

        CTkLabel(
            inner2,
            text="Average Daily",
            font=("Segoe UI", 13, "bold"),
            text_color="white"
        ).pack(anchor="w", padx=15, pady=(12, 5))

        CTkLabel(
            inner2,
            text=f"{data['avg_daily']:.1f}",
            font=("Segoe UI", 28, "bold"),
            text_color="white"
        ).pack(anchor="w", padx=15, pady=(0, 8))

        CTkLabel(
            inner2,
            text="Consultations per day",
            font=("Segoe UI", 10),
            text_color="#f3e8ff"
        ).pack(anchor="w", padx=15)

        # Card 3: Most Common Diagnosis
        card3 = CTkFrame(cards_frame, fg_color=card_colors[2][0], corner_radius=16, height=120)
        card3.pack(side="left", fill="x", expand=True, padx=8)

        inner3 = CTkFrame(card3, fg_color=card_colors[2][1], corner_radius=12)
        inner3.place(relx=0.02, rely=0.02, relwidth=0.96, relheight=0.96)

        CTkLabel(
            inner3,
            text="Most Common",
            font=("Segoe UI", 13, "bold"),
            text_color="white"
        ).pack(anchor="w", padx=15, pady=(12, 5))

        diagnosis_text = data['common_diagnosis']
        if len(diagnosis_text) > 25:
            diagnosis_text = diagnosis_text[:25] + "..."

        CTkLabel(
            inner3,
            text=diagnosis_text,
            font=("Segoe UI", 14, "bold"),
            text_color="white",
            wraplength=180
        ).pack(anchor="w", padx=15, pady=(0, 8))

        CTkLabel(
            inner3,
            text="Top diagnosis",
            font=("Segoe UI", 10),
            text_color="#dcfce7"
        ).pack(anchor="w", padx=15)

    def _create_bar_charts_grid(self, data, parent):
        """Create modern bar charts in grid layout"""
        row = 0
        col = 0

        # Consultation Trends
        if data['trends'][0] and data['trends'][1]:
            self._create_chart_in_grid(
                parent,
                f"Consultation Trends ({self.period_var.get()})",
                data['trends'][0],
                data['trends'][1],
                "bar",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

        # Sex Distribution
        if data['sex_distribution'][0] and data['sex_distribution'][1]:
            self._create_chart_in_grid(
                parent,
                "Sex Distribution",
                data['sex_distribution'][0],
                data['sex_distribution'][1],
                "bar",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

        # Age Distribution
        if data['age_distribution']:
            ages = list(data['age_distribution'].keys())
            counts = list(data['age_distribution'].values())
            self._create_chart_in_grid(
                parent,
                "Age Distribution",
                ages,
                counts,
                "bar",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

        # Diagnosis Breakdown
        if data['diagnosis_breakdown'][0] and data['diagnosis_breakdown'][1]:
            self._create_chart_in_grid(
                parent,
                "Top 5 Diagnoses",
                data['diagnosis_breakdown'][0],
                data['diagnosis_breakdown'][1],
                "bar",
                row, col
            )

    def _create_line_charts_grid(self, data, parent):
        """Create modern line charts in grid layout"""
        row = 0
        col = 0

        # Consultation Trends
        if data['trends'][0] and data['trends'][1]:
            self._create_chart_in_grid(
                parent,
                f"Consultation Trends ({self.period_var.get()})",
                data['trends'][0],
                data['trends'][1],
                "line",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

    def _create_pie_charts_grid(self, data, parent):
        """Create modern pie charts in grid layout"""
        row = 0
        col = 0

        # Diagnosis Breakdown
        if data['diagnosis_breakdown'][0] and data['diagnosis_breakdown'][1]:
            self._create_chart_in_grid(
                parent,
                "Diagnosis Breakdown",
                data['diagnosis_breakdown'][0],
                data['diagnosis_breakdown'][1],
                "pie",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

        # Sex Distribution
        if data['Sex_distribution'][0] and data['Sex_distribution'][1]:
            self._create_chart_in_grid(
                parent,
                "Sex Distribution",
                data['sex_distribution'][0],
                data['sex_distribution'][1],
                "pie",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

        # Age Distribution
        if data['age_distribution']:
            ages = list(data['age_distribution'].keys())
            counts = list(data['age_distribution'].values())
            self._create_chart_in_grid(
                parent,
                "Age Distribution",
                ages,
                counts,
                "pie",
                row, col
            )

    def _create_area_charts_grid(self, data, parent):
        """Create modern area charts in grid layout"""
        row = 0
        col = 0

        # Consultation Trends
        if data['trends'][0] and data['trends'][1]:
            self._create_chart_in_grid(
                parent,
                f"Consultation Trends ({self.period_var.get()})",
                data['trends'][0],
                data['trends'][1],
                "area",
                row, col
            )
            col += 1
            if col >= 2:
                col = 0
                row += 1

    def _create_chart_in_grid(self, parent, title, labels, values, chart_type, row, col):
        """Create a modern matplotlib chart in grid position WITHOUT maximize option"""
        chart_frame = CTkFrame(parent, fg_color="white", corner_radius=16)
        chart_frame.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
        chart_frame.grid_propagate(False)
        # Create label below chart for hover info
        info_label = CTkLabel(chart_frame, text="", font=("Segoe UI", 10), text_color="#374151")
        info_label.pack(fill="x", padx=15, pady=(5, 15))
        # Save the label as an attribute for easy access
        setattr(self, "_hover_info_label_" + str(row) + "_" + str(col), info_label)
        # Set minimum size
        chart_frame.configure(width=420, height=320)

        # Header WITHOUT maximize button
        header = CTkFrame(chart_frame, fg_color="white", height=40)
        header.pack(fill="x", padx=15, pady=(15, 5))

        CTkLabel(
            header,
            text=title,
            font=("Segoe UI", 14, "bold"),
            text_color="#1e293b"
        ).pack(side="left")

        # Create figure with appropriate size
        fig = Figure(figsize=(5.2, 3.8), dpi=100, facecolor='white')
        ax = fig.add_subplot(111)

        # Check if we have valid data
        if not labels or not values or len(labels) == 0 or len(values) == 0:
            ax.text(0.5, 0.5, "No data available",
                    ha='center', va='center', fontsize=12, color='gray')
            ax.set_title(title, fontsize=10, fontweight='bold')

            # Remove spines and ticks
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_visible(False)
            ax.spines['bottom'].set_visible(False)

            # Store figure reference
            self.figures.append(fig)

            # Create canvas
            canvas = FigureCanvasTkAgg(fig, chart_frame)
            canvas.draw()
            canvas_widget = canvas.get_tk_widget()
            canvas_widget.pack(fill="both", expand=True, padx=10, pady=(0, 15))
            self.canvases.append(canvas)
            return

        # Choose chart type with different colors for each category
        if chart_type == "bar":
            # Use different colors for each bar
            colors = cm.get_cmap('viridis', len(values))
            bar_colors = [colors(i) for i in range(len(values))]

            bars = ax.bar(labels, values, color=bar_colors, alpha=0.85,
                          edgecolor='white', linewidth=1.5)

            # Add value labels on bars
            for bar in bars:
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width() / 2., height + max(values) * 0.01,
                        f'{int(height)}', ha='center', va='bottom',
                        fontsize=9, fontweight='bold')

            # Store bars for hover events
            self._current_bars = bars
            self._current_labels = labels
            self._current_values = values
            self._current_title = title

            # Add hover tooltips for bar chart
            def hover_bar(event):
                if event.inaxes != ax:
                    info_label.configure(text="")
                    return
                found = False
                for i, bar in enumerate(bars):
                    if bar.contains(event)[0]:
                        label = labels[i]
                        value = values[i]
                        info_text = f"{label}: {value}"
                        info_label.configure(text=info_text)
                        found = True
                        break
                if not found:
                    info_label.configure(text="")

            fig.canvas.mpl_connect('motion_notify_event', hover_bar)

        elif chart_type == "line":
            # Different color for line chart
            # Convert labels to indices for plotting
            x_indices = list(range(len(labels)))

            # Plot with numeric x-axis but show labels
            line, = ax.plot(x_indices, values, color="#3b82f6", marker='o', linewidth=2.5, markersize=8,
                            markerfacecolor='white', markeredgewidth=2, markeredgecolor="#3b82f6")

            # Fill under line
            ax.fill_between(x_indices, values, alpha=0.2, color="#3b82f6")

            # Set x-tick labels
            ax.set_xticks(x_indices)
            ax.set_xticklabels(labels)

            # Add value labels on points
            for i, v in enumerate(values):
                ax.text(i, v + max(values) * 0.02, f'{int(v)}', ha='center', va='bottom',
                        fontsize=9, fontweight='bold',
                        bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.8))

            # Store data for hover events
            self._current_line = line
            self._current_labels = labels
            self._current_values = values
            self._current_x_indices = x_indices

            # Add hover tooltips for line chart
            def hover_line(event):
                if event.inaxes != ax:
                    info_label.configure(text="")
                    return
                x = event.xdata
                y = event.ydata
                if x is None or y is None:
                    info_label.configure(text="")
                    return
                # Find closest point
                distances = [np.sqrt((xi - x) ** 2 + (yi - y) ** 2) for xi, yi in zip(x_indices, values)]
                min_idx = distances.index(min(distances))
                if distances[min_idx] < 0.5:
                    label = labels[min_idx]
                    value = values[min_idx]
                    info_text = f"{label}: {value}"
                    info_label.configure(text=info_text)
                else:
                    info_label.configure(text="")

            fig.canvas.mpl_connect('motion_notify_event', hover_line)

        elif chart_type == "pie":
            # Different colors for each pie slice
            colors = cm.get_cmap('Set3', len(values))

            # Ensure values are numeric and labels are strings
            values_numeric = [float(v) for v in values]
            labels_str = [str(label) for label in labels]

            # Filter out zero values for pie chart
            filtered_labels = []
            filtered_values = []
            for label, value in zip(labels_str, values_numeric):
                if value > 0:
                    filtered_labels.append(label)
                    filtered_values.append(value)

            if filtered_values:  # Only create pie chart if we have non-zero values
                wedges, texts, autotexts = ax.pie(filtered_values, labels=filtered_labels, autopct='%1.1f%%',
                                                  startangle=90, colors=colors(range(len(filtered_values))),
                                                  textprops={'fontsize': 9},
                                                  wedgeprops={'edgecolor': 'white', 'linewidth': 1.5})

                # Make autopct bold
                for autotext in autotexts:
                    autotext.set_fontweight('bold')
                    autotext.set_fontsize(8)

                # Store wedges for hover events
                self._current_wedges = wedges
                self._current_filtered_labels = filtered_labels
                self._current_filtered_values = filtered_values

                # Add hover tooltips for pie chart
                def hover_pie(event):
                    if event.inaxes != ax:
                        info_label.configure(text="")
                        return
                    for i, wedge in enumerate(wedges):
                        if wedge.contains(event)[0]:
                            label = filtered_labels[i]
                            value = filtered_values[i]
                            percentage = (value / sum(filtered_values)) * 100
                            info_text = f"{label}: {value} ({percentage:.1f}%)"
                            info_label.configure(text=info_text)
                            return
                    info_label.configure(text="")
                fig.canvas.mpl_connect('motion_notify_event', hover_pie)
            else:
                # No data for pie chart
                ax.text(0.5, 0.5, "No data available",
                        ha='center', va='center', fontsize=12, color='gray')
                ax.set_title(title, fontsize=10, fontweight='bold')


        if chart_type != "pie":
            # Remove spines
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_color("#cbd5e1")
            ax.spines['bottom'].set_color("#cbd5e1")

            # Grid styling
            ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)

            # Set y-axis to integer values
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))

            # Rotate x-axis labels for better readability
            if len(labels) > 5:
                plt.setp(ax.get_xticklabels(), rotation=45, ha='right', fontsize=9)

        # Title and labels styling
        ax.title.set_color("#1e293b")
        ax.title.set_fontweight('bold')
        ax.title.set_fontsize(10)

        if chart_type != "pie":
            ax.xaxis.label.set_color("#475569")
            ax.yaxis.label.set_color("#475569")

        ax.tick_params(colors="#64748b", labelsize=9)

        # Store figure reference
        self.figures.append(fig)

        # Create canvas
        canvas = FigureCanvasTkAgg(fig, chart_frame)
        canvas.draw()
        canvas_widget = canvas.get_tk_widget()
        canvas_widget.pack(fill="both", expand=True, padx=10, pady=(0, 15))
        self.canvases.append(canvas)

    # --------------------  DATA FETCHING METHODS --------------------

    def _get_total_consultations(self):
        """Get total number of consultations for selected period"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()

            # Always use the same date filtering logic
            cur.execute(
                "SELECT COUNT(*) FROM ConsultationLog WHERE ConsultationDate >= %s AND ConsultationDate <= %s",
                (start_date, end_date))

            result = cur.fetchone()
            count = result[0] if result else 0
            cur.close()
            conn.close()
            return count
        except Exception as e:
            print(f"Error getting total consultations: {e}")
            return 0

    def _get_avg_daily_consultations(self):
        """Get average daily consultations for selected period"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()

            # Get total consultations for the period
            cur.execute("""
                SELECT COUNT(*) as count
                FROM ConsultationLog 
                WHERE ConsultationDate >= %s AND ConsultationDate <= %s
            """, (start_date, end_date))

            result = cur.fetchone()
            total = result[0] if result else 0

            # Calculate number of days in the period
            days = (end_date - start_date).days + 1

            cur.close()
            conn.close()

            if days > 0:
                return float(total) / float(days)
            return 0.0

        except Exception as e:
            print(f"Error getting average daily: {e}")
            return 0.0

    def _get_most_common_diagnosis(self):
        """Get most common diagnosis for selected period"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()

            cur.execute("""
                SELECT Diagnosis, COUNT(*) as count 
                FROM ConsultationLog 
                WHERE Diagnosis IS NOT NULL AND TRIM(Diagnosis) != '' 
                AND ConsultationDate >= %s AND ConsultationDate <= %s
                GROUP BY Diagnosis 
                ORDER BY count DESC 
                LIMIT 1
            """, (start_date, end_date))

            result = cur.fetchone()
            cur.close()
            conn.close()

            if result and result[0] and result[1] > 0:
                return result[0]
            return "No diagnosis data"
        except Exception as e:
            print(f"Error getting common diagnosis: {e}")
            return "N/A"

    def _get_consultation_trends(self):
        """Get consultation trends data for selected period - FIXED to show hourly for Today"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()
            period = self.period_var.get()

            dates = []
            counts = []

            if period == "Today":
                # Get consultation data for today by hour
                cur.execute("""
                    SELECT 
                        HOUR(CreatedAt) as hour,
                        COUNT(*) as count
                    FROM ConsultationLog
                    WHERE DATE(ConsultationDate) = CURDATE()
                    GROUP BY HOUR(CreatedAt)
                    ORDER BY hour
                """)

                results = cur.fetchall()

                # Initialize all hours (0-23) with 0
                hour_data = {}
                for hour in range(24):
                    hour_data[hour] = 0

                # Fill in actual data
                for hour, count in results:
                    if 0 <= hour < 24:
                        hour_data[hour] = count

                # Create labels and counts for all hours
                for hour in range(24):
                    # Format hour as 12-hour format with AM/PM
                    if hour == 0:
                        hour_str = "12 AM"
                    elif hour < 12:
                        hour_str = f"{hour} AM"
                    elif hour == 12:
                        hour_str = "12 PM"
                    else:
                        hour_str = f"{hour - 12} PM"

                    dates.append(hour_str)
                    counts.append(hour_data[hour])

                # Debug output
                print(f"Today's hourly consultation trends:")
                for i, (hour, count) in enumerate(zip(dates, counts)):
                    print(f"  {hour}: {count}")

            elif period == "Last 7 Days":
                # Generate dates for last 7 days
                for i in range(6, -1, -1):  # From 6 days ago to today
                    current_date = date.today() - timedelta(days=i)
                    date_str = current_date.strftime("%a\n%m/%d")
                    dates.append(date_str)

                    # Get count for this specific date
                    cur.execute("""
                        SELECT COUNT(*) 
                        FROM ConsultationLog 
                        WHERE ConsultationDate = %s
                    """, (current_date,))

                    result = cur.fetchone()
                    count = result[0] if result else 0
                    counts.append(count)

            elif period == "Monthly":
                # Get data for current month by day
                cur.execute("""
                    SELECT 
                        DAY(ConsultationDate) as day_num,
                        COUNT(*) as count
                    FROM ConsultationLog
                    WHERE ConsultationDate >= %s AND ConsultationDate <= %s
                    GROUP BY DAY(ConsultationDate)
                    ORDER BY day_num
                """, (start_date, end_date))

                results = cur.fetchall()

                # Get all days in the month
                days_in_month = (end_date - start_date).days + 1

                # Initialize all days with 0
                for day in range(1, days_in_month + 1):
                    dates.append(f"Day {day}")
                    counts.append(0)

                # Fill in actual data
                for day_num, count in results:
                    if 1 <= day_num <= days_in_month:
                        counts[day_num - 1] = count

            elif period == "Quarterly":
                # Get data by month for current quarter
                cur.execute("""
                    SELECT 
                        MONTH(ConsultationDate) as month_num,
                        COUNT(*) as count
                    FROM ConsultationLog
                    WHERE ConsultationDate >= %s AND ConsultationDate <= %s
                    GROUP BY MONTH(ConsultationDate)
                    ORDER BY month_num
                """, (start_date, end_date))

                results = cur.fetchall()
                month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

                # Get all months in the quarter
                start_month = start_date.month
                end_month = end_date.month

                for month_num in range(start_month, end_month + 1):
                    dates.append(month_names[month_num - 1])
                    counts.append(0)

                # Fill in actual data
                for month_num, count in results:
                    if start_month <= month_num <= end_month:
                        index = month_num - start_month
                        counts[index] = count

            elif period == "Yearly":
                # Get data by month for current year
                cur.execute("""
                    SELECT 
                        MONTH(ConsultationDate) as month_num,
                        COUNT(*) as count
                    FROM ConsultationLog
                    WHERE YEAR(ConsultationDate) = YEAR(%s)
                    GROUP BY MONTH(ConsultationDate)
                    ORDER BY month_num
                """, (end_date,))

                results = cur.fetchall()
                month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

                # Initialize all months
                for month in range(1, 13):
                    dates.append(month_names[month - 1])
                    counts.append(0)

                # Fill in actual data
                for month_num, count in results:
                    if 1 <= month_num <= 12:
                        counts[month_num - 1] = count

            cur.close()
            conn.close()

            # Debug output
            print(f"Period: {period}")
            print(f"Start Date: {start_date}")
            print(f"End Date: {end_date}")
            print(f"Dates: {dates}")
            print(f"Counts: {counts}")

            return dates, counts

        except Exception as e:
            print(f"Error getting trends: {e}")
            import traceback
            traceback.print_exc()

            # Return empty data
            return [], []

    def _get_diagnosis_breakdown(self):
        """Get diagnosis breakdown data for selected period"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()

            cur.execute("""
                SELECT 
                    CASE 
                        WHEN LENGTH(Diagnosis) > 20 THEN CONCAT(SUBSTRING(Diagnosis, 1, 20), '...')
                        ELSE Diagnosis
                    END as short_diagnosis,
                    COUNT(*) as count 
                FROM ConsultationLog 
                WHERE Diagnosis IS NOT NULL AND TRIM(Diagnosis) != '' 
                AND ConsultationDate >= %s AND ConsultationDate <= %s
                GROUP BY Diagnosis 
                ORDER BY count DESC
                LIMIT 5
            """, (start_date, end_date))

            results = cur.fetchall()
            cur.close()
            conn.close()

            labels = []
            sizes = []

            for row in results:
                if row[0] and row[1] > 0:  # Only include non-empty diagnoses with counts
                    labels.append(row[0])
                    sizes.append(row[1])

            # If no data, return empty lists
            return labels, sizes

        except Exception as e:
            print(f"Error getting diagnosis breakdown: {e}")
            return [], []

    def _get_sex_distribution(self):
        """Get sex distribution data for selected period"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()

            cur.execute("""
                SELECT Sex, COUNT(*) as count 
                FROM ConsultationLog 
                WHERE Sex IS NOT NULL AND TRIM(Sex) != '' 
                AND ConsultationDate >= %s AND ConsultationDate <= %s
                GROUP BY Sex
                ORDER BY Sex
            """, (start_date, end_date))

            results = cur.fetchall()
            cur.close()
            conn.close()

            labels = []
            counts = []

            for row in results:
                if row[0] and row[1] > 0:  # Only include non-empty sex with counts
                    labels.append(row[0])
                    counts.append(row[1])

            # If no data, return empty lists
            return labels, counts

        except Exception as e:
            print(f"Error getting sex distribution: {e}")
            return [], []

    def _get_age_distribution(self):
        """Get age distribution data for selected period"""
        try:
            conn = db_connect()
            cur = conn.cursor()
            start_date, end_date = self._get_period_dates()

            cur.execute("""
                SELECT 
                    CASE
                        WHEN Age < 18 THEN 'Under 18'
                        WHEN Age BETWEEN 18 AND 30 THEN '18-30'
                        WHEN Age BETWEEN 31 AND 50 THEN '31-50'
                        WHEN Age BETWEEN 51 AND 70 THEN '51-70'
                        ELSE 'Over 70'
                    END as age_group,
                    COUNT(*) as count
                FROM ConsultationLog 
                WHERE Age IS NOT NULL AND Age > 0
                AND ConsultationDate >= %s AND ConsultationDate <= %s
                GROUP BY age_group
                ORDER BY 
                    CASE age_group
                        WHEN 'Under 18' THEN 1
                        WHEN '18-30' THEN 2
                        WHEN '31-50' THEN 3
                        WHEN '51-70' THEN 4
                        ELSE 5
                    END
            """, (start_date, end_date))

            results = cur.fetchall()
            cur.close()
            conn.close()

            age_dist = {}
            for row in results:
                if row[0] and row[1] > 0:  # Only include non-empty groups with counts
                    age_dist[row[0]] = row[1]

            # If no data, return empty dict
            return age_dist

        except Exception as e:
            print(f"Error getting age distribution: {e}")
            return {}

    def _get_period_dates(self):
        """Calculate start and end dates based on selected period"""
        period = self.period_var.get()
        today = date.today()

        if period == "Today":
            return today, today
        elif period == "Last 7 Days":
            start_date = today - timedelta(days=6)
            return start_date, today
        elif period == "Monthly":
            # First day of current month
            start_date = date(today.year, today.month, 1)
            # Last day of current month
            if today.month == 12:
                end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = date(today.year, today.month + 1, 1) - timedelta(days=1)
            return start_date, end_date
        elif period == "Quarterly":
            # First day of current quarter
            quarter = (today.month - 1) // 3 + 1
            start_date = date(today.year, 3 * quarter - 2, 1)
            # Last day of current quarter
            if quarter == 4:
                end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = date(today.year, 3 * quarter + 1, 1) - timedelta(days=1)
            return start_date, end_date
        elif period == "Yearly":
            # First day of current year
            start_date = date(today.year, 1, 1)
            # Last day of current year
            end_date = date(today.year, 12, 31)
            return start_date, end_date

    def destroy(self):
        """Override destroy to clean up matplotlib figures"""
        self.is_visible = False
        self._clear_old_figures()
        super().destroy()