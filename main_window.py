#!/usr/bin/env python3
"""
Main Window Module

This module provides the main application window for the mocap visualizer,
integrating all UI components and visualization canvas in a modern layout.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import matplotlib

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import Axes3D
import threading
import time
from typing import Optional, List
from pathlib import Path

from data_sources import DataSourceManager
from mocap_data_source import MocapDataSource
from ui_components import TimelineScrubber, DataSourcePanel, StatusBar


class MainWindow:
    """
    Main application window for the mocap visualizer.

    Features:
    - Modern dark-themed UI
    - Matplotlib 3D visualization canvas
    - Timeline scrubber with playback controls
    - Data source management panel
    - Extensible for future data types
    """

    def __init__(self, root: tk.Tk):
        """
        Initialize the main window.

        Parameters:
        -----------
        root : tk.Tk
            Root Tkinter window
        """
        self.root = root
        self.root.title("OptiTrack Mocap Visualizer - Enhanced")
        self.root.geometry("1400x900")

        # Set dark theme colors
        self.colors = {
            "bg_dark": "#1e1e1e",
            "bg_medium": "#2b2b2b",
            "bg_light": "#3a3a3a",
            "fg_normal": "#ffffff",
            "fg_dim": "#aaaaaa",
            "accent": "#00ff00",
            "highlight": "#4a4a4a",
        }

        self.root.configure(bg=self.colors["bg_dark"])

        # Data management
        self.data_manager = DataSourceManager()
        self.current_artists = None
        self.is_playing = False
        self.playback_thread = None
        self.stop_playback = False

        # Setup UI
        self._setup_menu()
        self._setup_ui()

        # Bind cleanup on close
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _setup_menu(self):
        """Setup the menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Load Mocap Data...", command=self._load_mocap_data)
        file_menu.add_separator()
        file_menu.add_command(
            label="Export Animation...",
            command=self._export_animation,
            state=tk.DISABLED,
        )
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_closing)

        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="View", menu=view_menu)
        view_menu.add_command(label="Front View", command=lambda: self._set_view(0, 0))
        view_menu.add_command(label="Side View", command=lambda: self._set_view(0, 90))
        view_menu.add_command(label="Top View", command=lambda: self._set_view(90, 0))
        view_menu.add_command(
            label="Angle View", command=lambda: self._set_view(20, 45)
        )
        view_menu.add_separator()
        view_menu.add_command(label="Reset View", command=self._reset_view)

        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._show_about)

        self.file_menu = file_menu

    def _setup_ui(self):
        """Setup the main UI layout."""
        # Main container
        main_container = tk.Frame(self.root, bg=self.colors["bg_dark"])
        main_container.pack(fill=tk.BOTH, expand=True)

        # Configure grid weights
        main_container.columnconfigure(0, weight=0, minsize=250)  # Left panel
        main_container.columnconfigure(1, weight=1)  # Center (visualization)
        main_container.rowconfigure(0, weight=1)  # Main content
        main_container.rowconfigure(1, weight=0)  # Timeline
        main_container.rowconfigure(2, weight=0)  # Status bar

        # Left panel - Data sources
        self.data_panel = DataSourcePanel(
            main_container,
            bg=self.colors["bg_medium"],
            on_add=self._load_mocap_data,
            on_remove=self._remove_data_source,
            on_select=self._on_data_source_selected,
        )
        self.data_panel.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)

        # Center panel - Visualization
        viz_container = tk.Frame(main_container, bg=self.colors["bg_dark"])
        viz_container.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        viz_container.rowconfigure(0, weight=0)  # Toolbar
        viz_container.rowconfigure(1, weight=1)  # Canvas
        viz_container.columnconfigure(0, weight=1)

        # Create matplotlib figure
        self.fig = Figure(figsize=(10, 8), facecolor=self.colors["bg_medium"])
        self.ax = self.fig.add_subplot(
            111, projection="3d", facecolor=self.colors["bg_light"]
        )

        # Style the 3D plot
        self.ax.set_xlabel("X (mm)", color=self.colors["fg_dim"])
        self.ax.set_ylabel("Z (mm)", color=self.colors["fg_dim"])
        self.ax.set_zlabel("Y (mm)", color=self.colors["fg_dim"])
        self.ax.tick_params(colors=self.colors["fg_dim"])
        self.ax.xaxis.pane.fill = False
        self.ax.yaxis.pane.fill = False
        self.ax.zaxis.pane.fill = False
        self.ax.grid(True, alpha=0.3)

        # Add welcome text
        self.welcome_text = self.ax.text2D(
            0.5,
            0.5,
            "Load mocap data to begin\n(File → Load Mocap Data)",
            transform=self.ax.transAxes,
            ha="center",
            va="center",
            fontsize=14,
            color=self.colors["fg_dim"],
        )

        # Create canvas
        self.canvas = FigureCanvasTkAgg(self.fig, master=viz_container)
        self.canvas.draw()

        # Toolbar
        toolbar_frame = tk.Frame(viz_container, bg=self.colors["bg_medium"])
        toolbar_frame.grid(row=0, column=0, sticky="ew")

        self.toolbar = NavigationToolbar2Tk(self.canvas, toolbar_frame)
        self.toolbar.update()
        self.toolbar.config(background=self.colors["bg_medium"])
        for button in self.toolbar.winfo_children():
            button.config(background=self.colors["bg_light"])

        # Canvas widget
        canvas_widget = self.canvas.get_tk_widget()
        canvas_widget.config(bg=self.colors["bg_medium"])
        canvas_widget.grid(row=1, column=0, sticky="nsew")

        # Bottom panel - Timeline scrubber
        self.timeline = TimelineScrubber(
            main_container,
            duration=10.0,
            fps=30.0,
            on_seek=self._on_timeline_seek,
            on_play_pause=self._on_play_pause,
            bg=self.colors["bg_medium"],
        )
        self.timeline.grid(row=1, column=0, columnspan=2, sticky="ew", padx=0, pady=0)

        # Status bar
        self.status_bar = StatusBar(main_container, bg=self.colors["bg_medium"])
        self.status_bar.grid(row=2, column=0, columnspan=2, sticky="ew")

    def _load_mocap_data(self):
        """Load mocap data from file."""
        file_path = filedialog.askopenfilename(
            title="Select Mocap CSV File",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
        )

        if not file_path:
            return

        self.status_bar.set_text(f"Loading {Path(file_path).name}...")
        self.root.update()

        # Create and load data source
        mocap_source = MocapDataSource(name=Path(file_path).stem)

        if mocap_source.load(file_path):
            # Add to manager
            self.data_manager.add_data_source(mocap_source)

            # Update UI
            self.data_panel.add_source(mocap_source.name, mocap_source)

            # If this is the first source, set it as primary and visualize
            if self.data_manager.get_primary_source() == mocap_source:
                self._visualize_primary_source()

            self.status_bar.set_text(
                f"Loaded: {mocap_source.name} ({mocap_source.get_frame_count()} frames)"
            )
            self.file_menu.entryconfig("Export Animation...", state=tk.NORMAL)
        else:
            self.status_bar.set_text("Failed to load data")
            messagebox.showerror("Load Error", "Failed to load mocap data from file")

    def _remove_data_source(self):
        """Remove the selected data source."""
        index = self.data_panel.get_selected_index()
        if index is not None:
            sources = self.data_manager.get_all_sources()
            if index < len(sources):
                source = sources[index]
                self.data_manager.remove_data_source(source)
                self.data_panel.remove_selected()

                # If we removed the primary source, visualize the new primary
                if not self.data_manager.get_all_sources():
                    self._clear_visualization()
                    self.file_menu.entryconfig("Export Animation...", state=tk.DISABLED)
                elif self.data_manager.get_primary_source():
                    self._visualize_primary_source()

                self.status_bar.set_text(f"Removed data source: {source.name}")

    def _on_data_source_selected(self, index: int):
        """Handle data source selection."""
        sources = self.data_manager.get_all_sources()
        if index < len(sources):
            source = sources[index]
            self.data_manager.set_primary_source(source)

            # Update info panel
            metadata = source.get_metadata()
            info_dict = {
                "Type": source.get_data_type().upper(),
                "Duration": f"{source.get_duration():.2f}s",
                "Frames": source.get_frame_count(),
                "FPS": f"{source.get_fps():.1f}",
            }

            if source.get_data_type() == "mocap":
                info_dict["Markers"] = metadata.get("num_markers", 0)

            self.data_panel.update_info(info_dict)

            # Visualize this source
            self._visualize_primary_source()

    def _visualize_primary_source(self):
        """Visualize the primary data source."""
        source = self.data_manager.get_primary_source()
        if not source or not source.is_loaded():
            return

        # Clear previous visualization
        self.ax.clear()
        if self.welcome_text:
            self.welcome_text.set_visible(False)

        # Create visualization
        if hasattr(source, "create_visualization"):
            self.current_artists = source.create_visualization(self.ax)

        # Update timeline
        self.timeline.set_duration(source.get_duration(), source.get_fps())
        self.timeline.set_time(0.0)

        # Redraw
        self.canvas.draw()

        self.status_bar.set_text(f"Visualizing: {source.name}")

    def _clear_visualization(self):
        """Clear the visualization."""
        self.ax.clear()
        self.ax.set_xlabel("X (mm)", color=self.colors["fg_dim"])
        self.ax.set_ylabel("Z (mm)", color=self.colors["fg_dim"])
        self.ax.set_zlabel("Y (mm)", color=self.colors["fg_dim"])

        self.welcome_text = self.ax.text2D(
            0.5,
            0.5,
            "Load mocap data to begin\n(File → Load Mocap Data)",
            transform=self.ax.transAxes,
            ha="center",
            va="center",
            fontsize=14,
            color=self.colors["fg_dim"],
        )

        self.canvas.draw()
        self.current_artists = None

    def _on_timeline_seek(self, time: float):
        """Handle timeline seek event."""
        source = self.data_manager.get_primary_source()
        if not source or not source.is_loaded():
            return

        # Synchronize all data sources
        self.data_manager.synchronize_to_time(time)

        # Update visualization
        frame = source.get_frame_at_time(time)
        if hasattr(source, "update_visualization") and self.current_artists:
            source.update_visualization(frame, self.current_artists)
            self.canvas.draw()

    def _on_play_pause(self, is_playing: bool):
        """Handle play/pause event."""
        if is_playing:
            self._start_playback()
        else:
            self._stop_playback()

    def _start_playback(self):
        """Start playback in a separate thread."""
        if self.is_playing:
            return

        source = self.data_manager.get_primary_source()
        if not source or not source.is_loaded():
            self.timeline.set_playing(False)
            return

        self.is_playing = True
        self.stop_playback = False

        def playback_loop():
            fps = source.get_fps()
            duration = source.get_duration()
            speed = self.timeline.playback_speed
            start_time = time.time()
            start_mocap_time = self.timeline.get_time()

            while self.is_playing and not self.stop_playback:
                # Calculate elapsed real time
                elapsed_real_time = time.time() - start_time

                # Calculate mocap time based on elapsed real time and speed
                current_mocap_time = start_mocap_time + (elapsed_real_time * speed)

                # Check for loop
                if current_mocap_time >= duration:
                    if self.timeline.loop_enabled:
                        current_mocap_time = 0.0
                        start_time = time.time()
                        start_mocap_time = 0.0
                    else:
                        self.is_playing = False
                        self.root.after(0, lambda: self.timeline.set_playing(False))
                        break

                # Update timeline (this will trigger visualization update)
                self.root.after(
                    0, lambda t=current_mocap_time: self.timeline.set_time(t)
                )

                # Sleep for a short time to prevent CPU spinning
                time.sleep(0.016)  # ~60 FPS update rate

        self.playback_thread = threading.Thread(target=playback_loop, daemon=True)
        self.playback_thread.start()

    def _stop_playback(self):
        """Stop playback."""
        self.is_playing = False
        self.stop_playback = True

        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread.join(timeout=0.5)

    def _set_view(self, elev: float, azim: float):
        """Set the 3D view angle."""
        self.ax.view_init(elev=elev, azim=azim)
        self.canvas.draw()

    def _reset_view(self):
        """Reset the view to default angle."""
        self._set_view(20, 45)

    def _export_animation(self):
        """Export animation to file."""
        messagebox.showinfo(
            "Export Animation",
            "Animation export feature will be added in future update.\n\n"
            "For now, you can use the original mocap_visualizer.py with --save option.",
        )

    def _show_about(self):
        """Show about dialog."""
        about_text = """OptiTrack Mocap Visualizer - Enhanced

A modern, extensible motion capture visualization tool.

Features:
• 3D visualization of mocap data
• Interactive timeline scrubber
• Playback controls with speed adjustment
• Extensible architecture for future data types

Version: 2.0
"""
        messagebox.showinfo("About", about_text)

    def _on_closing(self):
        """Handle window closing."""
        self._stop_playback()
        self.root.quit()
        self.root.destroy()

    def run(self):
        """Start the application main loop."""
        self.root.mainloop()
