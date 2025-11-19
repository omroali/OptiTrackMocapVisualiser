#!/usr/bin/env python3
"""
UI Components Module

This module provides reusable UI components for the mocap visualizer,
including timeline scrubber, playback controls, and other widgets.
"""

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, Any
import threading


class TimelineScrubber(tk.Frame):
    """
    A timeline scrubber widget with playback controls.

    Features:
    - Draggable scrubber for seeking
    - Play/Pause button
    - Frame counter and time display
    - Speed control
    - Loop toggle
    """

    def __init__(
        self,
        parent,
        duration: float = 10.0,
        fps: float = 30.0,
        on_seek: Optional[Callable[[float], None]] = None,
        on_play_pause: Optional[Callable[[bool], None]] = None,
        **kwargs,
    ):
        """
        Initialize the timeline scrubber.

        Parameters:
        -----------
        parent : tk widget
            Parent widget
        duration : float
            Total duration in seconds
        fps : float
            Frames per second
        on_seek : callable, optional
            Callback when user seeks (receives time in seconds)
        on_play_pause : callable, optional
            Callback when play/pause is toggled (receives is_playing bool)
        """
        super().__init__(parent, **kwargs)

        self.duration = duration
        self.fps = fps
        self.current_time = 0.0
        self.is_playing = False
        self.loop_enabled = True
        self.playback_speed = 1.0

        self.on_seek_callback = on_seek
        self.on_play_pause_callback = on_play_pause

        self._setup_ui()

    def _setup_ui(self):
        """Setup the UI components."""
        # Configure grid
        self.columnconfigure(0, weight=0)  # Controls
        self.columnconfigure(1, weight=1)  # Timeline
        self.columnconfigure(2, weight=0)  # Info

        # Left panel - Playback controls
        control_frame = tk.Frame(self, bg="#2b2b2b")
        control_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        # Play/Pause button
        self.play_button = tk.Button(
            control_frame,
            text="▶",
            command=self._toggle_play_pause,
            width=3,
            height=1,
            bg="#4a4a4a",
            fg="white",
            font=("Arial", 14, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
        )
        self.play_button.pack(side=tk.LEFT, padx=2)

        # Stop/Reset button
        self.stop_button = tk.Button(
            control_frame,
            text="■",
            command=self._stop,
            width=3,
            height=1,
            bg="#4a4a4a",
            fg="white",
            font=("Arial", 14, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
        )
        self.stop_button.pack(side=tk.LEFT, padx=2)

        # Loop toggle
        self.loop_var = tk.BooleanVar(value=self.loop_enabled)
        self.loop_check = tk.Checkbutton(
            control_frame,
            text="Loop",
            variable=self.loop_var,
            command=self._toggle_loop,
            bg="#2b2b2b",
            fg="white",
            selectcolor="#4a4a4a",
            activebackground="#2b2b2b",
            activeforeground="white",
        )
        self.loop_check.pack(side=tk.LEFT, padx=5)

        # Speed control
        speed_frame = tk.Frame(control_frame, bg="#2b2b2b")
        speed_frame.pack(side=tk.LEFT, padx=5)

        tk.Label(
            speed_frame, text="Speed:", bg="#2b2b2b", fg="white", font=("Arial", 9)
        ).pack(side=tk.LEFT)

        self.speed_var = tk.StringVar(value="1.0x")
        self.speed_combo = ttk.Combobox(
            speed_frame,
            textvariable=self.speed_var,
            values=["0.25x", "0.5x", "0.75x", "1.0x", "1.5x", "2.0x", "4.0x"],
            width=6,
            state="readonly",
        )
        self.speed_combo.pack(side=tk.LEFT, padx=2)
        self.speed_combo.bind("<<ComboboxSelected>>", self._on_speed_changed)

        # Center panel - Timeline slider
        timeline_frame = tk.Frame(self, bg="#2b2b2b")
        timeline_frame.grid(row=0, column=1, sticky="ew", padx=10, pady=5)
        timeline_frame.columnconfigure(0, weight=1)

        # Time labels
        time_label_frame = tk.Frame(timeline_frame, bg="#2b2b2b")
        time_label_frame.grid(row=0, column=0, sticky="ew")
        time_label_frame.columnconfigure(1, weight=1)

        self.current_time_label = tk.Label(
            time_label_frame,
            text="00:00.000",
            bg="#2b2b2b",
            fg="#00ff00",
            font=("Courier", 10, "bold"),
        )
        self.current_time_label.grid(row=0, column=0, sticky="w")

        self.duration_label = tk.Label(
            time_label_frame,
            text=self._format_time(self.duration),
            bg="#2b2b2b",
            fg="white",
            font=("Courier", 10),
        )
        self.duration_label.grid(row=0, column=2, sticky="e")

        # Timeline slider
        self.timeline_slider = tk.Scale(
            timeline_frame,
            from_=0,
            to=self.duration,
            orient=tk.HORIZONTAL,
            resolution=1.0 / self.fps,
            command=self._on_slider_moved,
            showvalue=False,
            bg="#2b2b2b",
            fg="white",
            troughcolor="#4a4a4a",
            activebackground="#00ff00",
            highlightthickness=0,
            sliderrelief=tk.FLAT,
            length=400,
        )
        self.timeline_slider.grid(row=1, column=0, sticky="ew", pady=5)

        # Right panel - Info display
        info_frame = tk.Frame(self, bg="#2b2b2b")
        info_frame.grid(row=0, column=2, sticky="nsew", padx=5, pady=5)

        self.frame_label = tk.Label(
            info_frame, text="Frame: 0 / 0", bg="#2b2b2b", fg="white", font=("Arial", 9)
        )
        self.frame_label.pack(side=tk.TOP, anchor="e")

        self.fps_label = tk.Label(
            info_frame,
            text=f"FPS: {self.fps:.1f}",
            bg="#2b2b2b",
            fg="#aaaaaa",
            font=("Arial", 9),
        )
        self.fps_label.pack(side=tk.TOP, anchor="e")

    def _format_time(self, seconds: float) -> str:
        """Format time in MM:SS.mmm format."""
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes:02d}:{secs:06.3f}"

    def _toggle_play_pause(self):
        """Toggle play/pause state."""
        self.is_playing = not self.is_playing
        self.play_button.config(text="⏸" if self.is_playing else "▶")

        if self.on_play_pause_callback:
            self.on_play_pause_callback(self.is_playing)

    def _stop(self):
        """Stop playback and reset to beginning."""
        self.is_playing = False
        self.play_button.config(text="▶")
        self.set_time(0.0)

        if self.on_play_pause_callback:
            self.on_play_pause_callback(False)

    def _toggle_loop(self):
        """Toggle loop mode."""
        self.loop_enabled = self.loop_var.get()

    def _on_speed_changed(self, event=None):
        """Handle speed change."""
        speed_str = self.speed_var.get()
        self.playback_speed = float(speed_str.replace("x", ""))

    def _on_slider_moved(self, value):
        """Handle slider movement."""
        time = float(value)
        self.current_time = time
        self._update_displays()

        if self.on_seek_callback:
            self.on_seek_callback(time)

    def set_duration(self, duration: float, fps: float = None):
        """
        Set the timeline duration.

        Parameters:
        -----------
        duration : float
            Duration in seconds
        fps : float, optional
            Frames per second (if different from current)
        """
        self.duration = duration
        if fps is not None:
            self.fps = fps
            self.fps_label.config(text=f"FPS: {self.fps:.1f}")

        self.timeline_slider.config(to=duration, resolution=1.0 / self.fps)
        self.duration_label.config(text=self._format_time(duration))
        self._update_displays()

    def set_time(self, time: float):
        """
        Set the current time.

        Parameters:
        -----------
        time : float
            Time in seconds
        """
        self.current_time = max(0.0, min(time, self.duration))
        self.timeline_slider.set(self.current_time)
        self._update_displays()

    def get_time(self) -> float:
        """Get the current time."""
        return self.current_time

    def get_frame(self) -> int:
        """Get the current frame number."""
        return int(self.current_time * self.fps)

    def set_playing(self, playing: bool):
        """
        Set the playing state.

        Parameters:
        -----------
        playing : bool
            True to play, False to pause
        """
        if self.is_playing != playing:
            self._toggle_play_pause()

    def _update_displays(self):
        """Update time and frame displays."""
        self.current_time_label.config(text=self._format_time(self.current_time))
        current_frame = int(self.current_time * self.fps)
        total_frames = int(self.duration * self.fps)
        self.frame_label.config(text=f"Frame: {current_frame} / {total_frames}")


class DataSourcePanel(tk.Frame):
    """
    Panel for managing data sources.

    Features:
    - List of loaded data sources
    - Add/Remove buttons
    - Data source information display
    """

    def __init__(
        self,
        parent,
        on_add: Optional[Callable] = None,
        on_remove: Optional[Callable] = None,
        on_select: Optional[Callable] = None,
        **kwargs,
    ):
        """
        Initialize the data source panel.

        Parameters:
        -----------
        parent : tk widget
            Parent widget
        on_add : callable, optional
            Callback when add button is clicked
        on_remove : callable, optional
            Callback when remove button is clicked
        on_select : callable, optional
            Callback when a data source is selected
        """
        super().__init__(parent, **kwargs)

        self.on_add_callback = on_add
        self.on_remove_callback = on_remove
        self.on_select_callback = on_select

        self._setup_ui()

    def _setup_ui(self):
        """Setup the UI components."""
        # Title
        title_label = tk.Label(
            self,
            text="Data Sources",
            bg="#2b2b2b",
            fg="white",
            font=("Arial", 12, "bold"),
        )
        title_label.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        # Listbox for data sources
        list_frame = tk.Frame(self, bg="#2b2b2b")
        list_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.source_listbox = tk.Listbox(
            list_frame,
            bg="#3a3a3a",
            fg="white",
            selectbackground="#00ff00",
            selectforeground="black",
            font=("Arial", 10),
            yscrollcommand=scrollbar.set,
            relief=tk.FLAT,
        )
        self.source_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.source_listbox.yview)

        self.source_listbox.bind("<<ListboxSelect>>", self._on_select)

        # Info display
        self.info_text = tk.Text(
            self,
            height=6,
            bg="#3a3a3a",
            fg="#aaaaaa",
            font=("Courier", 9),
            relief=tk.FLAT,
            wrap=tk.WORD,
        )
        self.info_text.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        self.info_text.config(state=tk.DISABLED)

        # Buttons
        button_frame = tk.Frame(self, bg="#2b2b2b")
        button_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        self.add_button = tk.Button(
            button_frame,
            text="+ Add Data",
            command=self._on_add,
            bg="#4a4a4a",
            fg="white",
            font=("Arial", 10),
            relief=tk.FLAT,
            cursor="hand2",
        )
        self.add_button.pack(side=tk.LEFT, padx=2, expand=True, fill=tk.X)

        self.remove_button = tk.Button(
            button_frame,
            text="- Remove",
            command=self._on_remove,
            bg="#4a4a4a",
            fg="white",
            font=("Arial", 10),
            relief=tk.FLAT,
            cursor="hand2",
            state=tk.DISABLED,
        )
        self.remove_button.pack(side=tk.LEFT, padx=2, expand=True, fill=tk.X)

    def add_source(self, name: str, data: Any = None):
        """
        Add a data source to the list.

        Parameters:
        -----------
        name : str
            Name of the data source
        data : Any, optional
            Associated data object
        """
        self.source_listbox.insert(tk.END, name)

    def remove_selected(self):
        """Remove the selected data source."""
        selection = self.source_listbox.curselection()
        if selection:
            self.source_listbox.delete(selection[0])
            self.info_text.config(state=tk.NORMAL)
            self.info_text.delete(1.0, tk.END)
            self.info_text.config(state=tk.DISABLED)
            self.remove_button.config(state=tk.DISABLED)

    def get_selected_index(self) -> Optional[int]:
        """Get the index of the selected data source."""
        selection = self.source_listbox.curselection()
        return selection[0] if selection else None

    def update_info(self, info_dict: dict):
        """
        Update the info display.

        Parameters:
        -----------
        info_dict : dict
            Dictionary of information to display
        """
        self.info_text.config(state=tk.NORMAL)
        self.info_text.delete(1.0, tk.END)

        for key, value in info_dict.items():
            self.info_text.insert(tk.END, f"{key}: {value}\n")

        self.info_text.config(state=tk.DISABLED)

    def _on_add(self):
        """Handle add button click."""
        if self.on_add_callback:
            self.on_add_callback()

    def _on_remove(self):
        """Handle remove button click."""
        if self.on_remove_callback:
            self.on_remove_callback()

    def _on_select(self, event):
        """Handle selection change."""
        selection = self.source_listbox.curselection()
        if selection:
            self.remove_button.config(state=tk.NORMAL)
            if self.on_select_callback:
                self.on_select_callback(selection[0])
        else:
            self.remove_button.config(state=tk.DISABLED)


class StatusBar(tk.Frame):
    """Simple status bar widget."""

    def __init__(self, parent, **kwargs):
        """Initialize the status bar."""
        super().__init__(parent, **kwargs)

        self.label = tk.Label(
            self,
            text="Ready",
            bg="#2b2b2b",
            fg="#aaaaaa",
            font=("Arial", 9),
            anchor=tk.W,
        )
        self.label.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=2)

    def set_text(self, text: str):
        """Set the status bar text."""
        self.label.config(text=text)
