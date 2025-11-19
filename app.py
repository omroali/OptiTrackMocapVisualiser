#!/usr/bin/env python3
"""
OptiTrack Mocap Visualizer - Enhanced Edition
Main Application Entry Point

A modern, extensible motion capture visualization application with:
- Clean, modern UI with dark theme
- Interactive 3D visualization
- Timeline scrubber with playback controls
- Extensible architecture for multiple data types
- Future support for images, RGBD data, and more

Usage:
    python app.py
    python app.py --file path/to/mocap.csv
"""

import tkinter as tk
import argparse
import sys
from pathlib import Path

# Import main window
from main_window import MainWindow
from mocap_data_source import MocapDataSource


def main():
    """Main application entry point."""
    parser = argparse.ArgumentParser(
        description="OptiTrack Mocap Visualizer - Enhanced Edition"
    )
    parser.add_argument(
        "--file",
        "-f",
        type=str,
        help="Path to mocap CSV file to load on startup",
        default=None,
    )
    parser.add_argument(
        "--theme",
        type=str,
        choices=["dark", "light"],
        default="dark",
        help="UI theme (default: dark)",
    )

    args = parser.parse_args()

    # Create root window
    root = tk.Tk()

    # Create and configure main window
    app = MainWindow(root)

    # Load file if specified
    if args.file:
        file_path = Path(args.file)
        if file_path.exists():
            print(f"Loading file: {file_path}")
            # Load the file automatically
            mocap_source = MocapDataSource(name=file_path.stem)
            if mocap_source.load(str(file_path)):
                app.data_manager.add_data_source(mocap_source)
                app.data_panel.add_source(mocap_source.name, mocap_source)
                app._visualize_primary_source()
                app.status_bar.set_text(
                    f"Loaded: {mocap_source.name} ({mocap_source.get_frame_count()} frames)"
                )
                app.file_menu.entryconfig("Export Animation...", state=tk.NORMAL)
            else:
                print(f"Error: Failed to load {file_path}", file=sys.stderr)
        else:
            print(f"Error: File not found: {file_path}", file=sys.stderr)

    # Run application
    app.run()


if __name__ == "__main__":
    main()
