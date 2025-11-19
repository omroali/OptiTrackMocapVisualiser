#!/usr/bin/env python3
"""
OptiTrack Motion Capture Data Visualizer

This script loads and visualizes motion capture data from OptiTrack CSV files.
Features:
- 3D visualization of marker positions over time
- Animation playback with adjustable speed
- Loop mode
- Time range selection
- Pause/play controls
- Frame counter display
- Save animation to video file
"""

import numpy as np
import pandas as pd
import argparse
import sys
from pathlib import Path

# Set matplotlib backend before importing pyplot
import matplotlib
import os

# Try to detect if we have a display available
if os.environ.get('DISPLAY') is None and sys.platform != 'darwin':
    # No display available, use Agg backend
    matplotlib.use('Agg')
    INTERACTIVE_MODE = False
else:
    # Try interactive backends in order of preference
    backends_to_try = ['TkAgg', 'Qt5Agg', 'GTK3Agg', 'WXAgg']
    for backend in backends_to_try:
        try:
            matplotlib.use(backend, force=True)
            INTERACTIVE_MODE = True
            break
        except:
            continue
    else:
        # Fall back to Agg if no interactive backend works
        matplotlib.use('Agg')
        INTERACTIVE_MODE = False

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, FFMpegWriter, PillowWriter
from matplotlib.widgets import Button, Slider, TextBox


class OptiTrackVisualizer:
    def __init__(self, csv_file, start_time=None, end_time=None, loop=True, fps=30,
                 playback_speed=1.0, save_path=None, show_axes=True):
        """
        Initialize the OptiTrack visualizer.

        Parameters:
        -----------
        csv_file : str
            Path to the OptiTrack CSV file
        start_time : float, optional
            Start time in seconds (default: beginning)
        end_time : float, optional
            End time in seconds (default: end)
        loop : bool
            Whether to loop the animation
        fps : int
            Output frames per second (default: 30)
        playback_speed : float
            Playback speed multiplier (1.0 = real-time, 2.0 = 2x speed, etc.)
        save_path : str, optional
            Path to save animation (as .mp4 or .gif)
        show_axes : bool
            Whether to show axis labels and grid
        """
        self.csv_file = csv_file
        self.loop = loop
        self.fps = fps
        self.playback_speed = playback_speed
        self.paused = False
        self.current_frame = 0
        self.save_path = save_path
        self.show_axes = show_axes

        # Load and parse the data
        self.load_data()

        # Set time range
        self.set_time_range(start_time, end_time)

        # Setup the plot
        self.setup_plot()

    def load_data(self):
        """Load and parse the OptiTrack CSV file."""
        print(f"Loading {self.csv_file}...")

        # Read the metadata from the first row
        with open(self.csv_file, 'r') as f:
            metadata_line = f.readline().strip()

        metadata = {}
        parts = metadata_line.split(',')
        for i in range(0, len(parts)-1, 2):
            if i+1 < len(parts):
                metadata[parts[i]] = parts[i+1]

        self.capture_fps = float(metadata.get('Capture Frame Rate', 120))
        self.total_frames = int(metadata.get('Total Frames in Take', 0))

        print(f"  Capture FPS: {self.capture_fps}")
        print(f"  Total Frames: {self.total_frames}")

        # Read the actual data (skip the header rows)
        # The data starts at row 7 (0-indexed row 6)
        df = pd.read_csv(self.csv_file, skiprows=7)

        print(f"  DataFrame shape: {df.shape}")
        print(f"  Columns: {len(df.columns)}")
        print(f"  First 15 column names: {list(df.columns[:15])}")

        # Get frame numbers and time
        self.frames = df['Frame'].values
        self.times = df['Time (Seconds)'].values

        # Extract X, Y, Z columns for all markers
        # Columns are: Frame, Time, X, Y, Z, X, Y, Z, ...
        # So we want columns starting from index 2 with pattern X, Y, Z
        data_columns = df.columns[2:]  # Skip Frame and Time

        print(f"  Data columns (after Frame and Time): {len(data_columns)}")
        print(f"  First 15 data column names: {list(data_columns[:15])}")

        # Group columns into X, Y, Z triplets
        self.markers_data = []
        for i in range(0, len(data_columns), 3):
            if i+2 < len(data_columns):
                x_col = data_columns[i]
                y_col = data_columns[i+1]
                z_col = data_columns[i+2]

                # Extract X, Y, Z data for this marker
                marker_data = df[[x_col, y_col, z_col]].values
                self.markers_data.append(marker_data)

        self.num_markers = len(self.markers_data)
        print(f"  Number of markers: {self.num_markers}")

        # Convert list to numpy array for easier manipulation
        # Shape: (num_markers, num_frames, 3) -> (num_frames, num_markers, 3)
        self.markers_data = np.array(self.markers_data).transpose(1, 0, 2)

        print(f"  Data shape: {self.markers_data.shape}")

        # Check how many valid markers in first frame
        first_frame = self.markers_data[0]
        valid_first = ~np.isnan(first_frame[:, 0])
        print(f"  Valid markers in first frame: {valid_first.sum()}")

        print("Data loaded successfully!\n")

    def set_time_range(self, start_time=None, end_time=None):
        """Set the time range for visualization."""
        if start_time is None:
            start_time = self.times[0]
        if end_time is None:
            end_time = self.times[-1]

        # Find frame indices for the time range
        start_idx = np.argmin(np.abs(self.times - start_time))
        end_idx = np.argmin(np.abs(self.times - end_time))

        # Ensure end_idx is after start_idx
        if end_idx <= start_idx:
            end_idx = len(self.times) - 1

        self.start_idx = start_idx
        self.end_idx = end_idx

        # Calculate frame skip to achieve desired playback speed
        # capture_fps * playback_speed / output_fps = frames to skip
        frame_skip = max(1, int(self.capture_fps * self.playback_speed / self.fps))

        # Create list of frame indices with skipping
        all_frames = range(start_idx, end_idx + 1)
        self.frame_indices = list(all_frames[::frame_skip])

        duration = self.times[end_idx] - self.times[start_idx]
        output_duration = len(self.frame_indices) / self.fps

        print(f"Time range: {self.times[start_idx]:.2f}s to {self.times[end_idx]:.2f}s (duration: {duration:.2f}s)")
        print(f"Frame range: {self.frames[start_idx]} to {self.frames[end_idx]}")
        print(f"Capture FPS: {self.capture_fps:.0f}, Output FPS: {self.fps}, Frame skip: {frame_skip}")
        print(f"Playback speed: {self.playback_speed}x")
        print(f"Total frames: {len(all_frames)} -> {len(self.frame_indices)} (output duration: {output_duration:.2f}s)\n")

    def setup_plot(self):
        """Setup the matplotlib figure and 3D axis."""
        self.fig = plt.figure(figsize=(12, 8))

        # Create 3D axis
        self.ax = self.fig.add_subplot(111, projection='3d')

        # Calculate bounds from all data
        # OptiTrack: X (side), Y (up/vertical), Z (depth)
        # Matplotlib 3D: X (side), Y (depth), Z (up/vertical)
        # So we need to swap Y and Z when plotting
        valid_data = self.markers_data[~np.isnan(self.markers_data)]
        if len(valid_data) > 0:
            # Find min/max for each dimension
            x_data = self.markers_data[:, :, 0].flatten()  # X stays X
            y_data = self.markers_data[:, :, 1].flatten()  # Y (vertical in data)
            z_data = self.markers_data[:, :, 2].flatten()  # Z (depth in data)

            x_min, x_max = np.nanmin(x_data), np.nanmax(x_data)
            y_min, y_max = np.nanmin(y_data), np.nanmax(y_data)
            z_min, z_max = np.nanmin(z_data), np.nanmax(z_data)

            # Add some padding
            padding = 100  # mm
            self.bounds = {
                'x': (x_min - padding, x_max + padding),
                'y': (z_min - padding, z_max + padding),  # matplotlib Y = data Z
                'z': (y_min - padding, y_max + padding)   # matplotlib Z = data Y
            }
        else:
            self.bounds = {
                'x': (-1000, 1000),
                'y': (-1000, 1000),
                'z': (-1000, 1000)
            }

        # Set initial view
        self.ax.set_xlim(self.bounds['x'])
        self.ax.set_ylim(self.bounds['y'])
        self.ax.set_zlim(self.bounds['z'])

        # Configure axis visibility
        if self.show_axes:
            self.ax.set_xlabel('X (mm)')
            self.ax.set_ylabel('Z (mm)')  # depth
            self.ax.set_zlabel('Y (mm)')  # vertical
        else:
            # Hide axis labels and ticks, but keep floor grid
            self.ax.set_xlabel('')
            self.ax.set_ylabel('')
            self.ax.set_zlabel('')

            # Remove tick labels but keep ticks/grid
            self.ax.set_xticklabels([])
            self.ax.set_yticklabels([])
            self.ax.set_zticklabels([])

            # Make the background panes transparent except for floor
            self.ax.xaxis.pane.fill = False
            self.ax.yaxis.pane.fill = False
            self.ax.zaxis.pane.fill = False

            # Set floor pane (Z pane at bottom) to be visible with light color
            self.ax.zaxis.pane.set_edgecolor('gray')
            self.ax.zaxis.pane.set_alpha(0.1)
            self.ax.zaxis.pane.fill = True
            self.ax.zaxis.pane.set_facecolor('lightgray')

            # Keep grid on floor
            self.ax.grid(True, alpha=0.3)

        # Set default view angle
        self.ax.view_init(elev=20, azim=45)

        # Initialize scatter plot with first frame data
        positions = self.markers_data[self.start_idx]
        valid_mask = ~np.isnan(positions[:, 0])
        valid_positions = positions[valid_mask]

        # Swap Y and Z for proper vertical display
        self.scatter = self.ax.scatter(
            valid_positions[:, 0],  # X
            valid_positions[:, 2],  # Z -> matplotlib Y
            valid_positions[:, 1],  # Y -> matplotlib Z (vertical)
            c='red', marker='o', s=50, alpha=0.8
        )

        # Add title with frame info
        self.title = self.ax.set_title('Frame 0 / 0 | Time: 0.00s')

        # Adjust layout to make room for controls
        self.fig.subplots_adjust(bottom=0.15)

    def update_frame(self, frame_idx):
        """Update the plot for a given frame index."""
        if self.paused:
            return [self.scatter]

        # Get the actual frame index within the selected range
        actual_idx = list(self.frame_indices)[self.current_frame]

        # Get marker positions for this frame
        positions = self.markers_data[actual_idx]

        # Filter out NaN values (missing markers)
        valid_mask = ~np.isnan(positions[:, 0])
        valid_positions = positions[valid_mask]

        # Progress indicator every 100 frames
        if self.current_frame % 100 == 0:
            print(f"Processing frame {self.current_frame}/{len(self.frame_indices)}...")

        # Remove old scatter plot and create new one
        # This is the most reliable way to update 3D scatter plots
        self.scatter.remove()

        if len(valid_positions) > 0:
            # Swap Y and Z for proper vertical display
            self.scatter = self.ax.scatter(
                valid_positions[:, 0],  # X
                valid_positions[:, 2],  # Z -> matplotlib Y (depth)
                valid_positions[:, 1],  # Y -> matplotlib Z (vertical)
                c='red', marker='o', s=50, alpha=0.8
            )
        else:
            # If no valid points, create empty scatter
            self.scatter = self.ax.scatter([], [], [], c='red', marker='o', s=50, alpha=0.8)

        # Update title
        frame_num = self.frames[actual_idx]
        time = self.times[actual_idx]
        total = len(self.frame_indices)
        self.title.set_text(f'Frame {self.current_frame + 1} / {total} | Frame #{frame_num} | Time: {time:.3f}s')

        # Increment frame counter
        self.current_frame += 1
        if self.current_frame >= len(self.frame_indices):
            if self.loop:
                self.current_frame = 0
            else:
                if hasattr(self, 'anim'):
                    self.anim.event_source.stop()
                self.current_frame = len(self.frame_indices) - 1

        return [self.scatter]

    def toggle_pause(self, event):
        """Toggle pause/play."""
        self.paused = not self.paused
        if self.paused:
            self.btn_pause.label.set_text('Play')
        else:
            self.btn_pause.label.set_text('Pause')

    def reset(self, event):
        """Reset to the beginning."""
        self.current_frame = 0
        self.paused = False
        self.btn_pause.label.set_text('Pause')

    def view_front(self, event):
        """Set camera to front view."""
        self.ax.view_init(elev=0, azim=0)
        self.fig.canvas.draw_idle()

    def view_side(self, event):
        """Set camera to side view."""
        self.ax.view_init(elev=0, azim=90)
        self.fig.canvas.draw_idle()

    def view_top(self, event):
        """Set camera to top view."""
        self.ax.view_init(elev=90, azim=0)
        self.fig.canvas.draw_idle()

    def view_angle(self, event):
        """Set camera to angled view."""
        self.ax.view_init(elev=20, azim=45)
        self.fig.canvas.draw_idle()

    def add_controls(self):
        """Add interactive controls."""
        # Pause/Play button
        ax_pause = self.fig.add_axes([0.35, 0.05, 0.08, 0.04])
        self.btn_pause = Button(ax_pause, 'Pause')
        self.btn_pause.on_clicked(self.toggle_pause)

        # Reset button
        ax_reset = self.fig.add_axes([0.44, 0.05, 0.08, 0.04])
        btn_reset = Button(ax_reset, 'Reset')
        btn_reset.on_clicked(self.reset)

        # View buttons
        ax_front = self.fig.add_axes([0.55, 0.05, 0.08, 0.04])
        btn_front = Button(ax_front, 'Front')
        btn_front.on_clicked(self.view_front)

        ax_side = self.fig.add_axes([0.64, 0.05, 0.08, 0.04])
        btn_side = Button(ax_side, 'Side')
        btn_side.on_clicked(self.view_side)

        ax_top = self.fig.add_axes([0.73, 0.05, 0.08, 0.04])
        btn_top = Button(ax_top, 'Top')
        btn_top.on_clicked(self.view_top)

        ax_angle = self.fig.add_axes([0.82, 0.05, 0.08, 0.04])
        btn_angle = Button(ax_angle, 'Angle')
        btn_angle.on_clicked(self.view_angle)

    def show(self):
        """Show the animation or save it to a file."""
        # Calculate interval in milliseconds for desired FPS
        interval = 1000 / self.fps

        # Create animation
        self.anim = FuncAnimation(
            self.fig,
            self.update_frame,
            frames=len(self.frame_indices),
            interval=interval,
            blit=False,
            repeat=self.loop
        )

        if self.save_path:
            # Save animation to file
            print(f"\nSaving animation to {self.save_path}...")

            ext = Path(self.save_path).suffix.lower()

            if ext == '.gif':
                writer = PillowWriter(fps=self.fps)
                self.anim.save(self.save_path, writer=writer)
            elif ext == '.mp4':
                # Try to use ffmpeg
                try:
                    writer = FFMpegWriter(fps=self.fps, bitrate=1800)
                    self.anim.save(self.save_path, writer=writer)
                except Exception as e:
                    print(f"Error: Could not save as MP4. Make sure ffmpeg is installed.")
                    print(f"Error details: {e}")
                    print("\nTrying to save as GIF instead...")
                    gif_path = Path(self.save_path).with_suffix('.gif')
                    writer = PillowWriter(fps=self.fps)
                    self.anim.save(str(gif_path), writer=writer)
                    print(f"Saved as {gif_path}")
                    return
            else:
                print(f"Unsupported file format: {ext}")
                print("Supported formats: .mp4, .gif")
                return

            print(f"Animation saved successfully!")
        else:
            # Add controls only for interactive mode
            if INTERACTIVE_MODE:
                self.add_controls()
                plt.show()
            else:
                print("\nError: No display available for interactive mode.")
                print("Please use --save option to save the animation to a file instead:")
                print(f"  python mocap_visualizer.py \"{self.csv_file}\" --save output.gif")
                print(f"  python mocap_visualizer.py \"{self.csv_file}\" --save output.mp4")


def main():
    parser = argparse.ArgumentParser(
        description='Visualize OptiTrack motion capture data',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Visualize entire file (interactive)
  python mocap_visualizer.py "Take 2025-11-19 12.52.18 PM.csv"

  # Save animation as GIF
  python mocap_visualizer.py "Take 2025-11-19 12.52.18 PM.csv" --save output.gif

  # Save animation as MP4 video
  python mocap_visualizer.py "Take 2025-11-19 12.52.18 PM.csv" --save output.mp4

  # Save specific time range
  python mocap_visualizer.py "Take 2025-11-19 12.52.18 PM.csv" --start 1.0 --end 5.0 --save clip.gif

  # Adjust playback speed
  python mocap_visualizer.py "Take 2025-11-19 12.52.18 PM.csv" --fps 60 --save fast.gif
        """
    )

    parser.add_argument('csv_file', help='Path to OptiTrack CSV file')
    parser.add_argument('--start', type=float, default=None,
                       help='Start time in seconds (default: beginning)')
    parser.add_argument('--end', type=float, default=None,
                       help='End time in seconds (default: end)')
    parser.add_argument('--no-loop', action='store_true',
                       help='Disable looping (for interactive mode)')
    parser.add_argument('--fps', type=int, default=30,
                       help='Output frames per second (default: 30)')
    parser.add_argument('--speed', type=float, default=1.0,
                       help='Playback speed multiplier: 1.0=real-time, 2.0=2x speed, 0.5=slow-mo (default: 1.0)')
    parser.add_argument('--no-axes', action='store_true',
                       help='Hide axis labels and grid for cleaner visualization')
    parser.add_argument('--save', type=str, default=None, metavar='FILE',
                       help='Save animation to file (.mp4 or .gif) instead of displaying')

    args = parser.parse_args()

    # Check if file exists
    if not Path(args.csv_file).exists():
        print(f"Error: File '{args.csv_file}' not found!")
        sys.exit(1)

    # Print mode information
    if args.save:
        print(f"Mode: Saving animation to file")
        print(f"Output: {args.save}\n")
    elif INTERACTIVE_MODE:
        print(f"Mode: Interactive visualization\n")
    else:
        print(f"Mode: No display available")
        print(f"Please use --save option to save animation to a file\n")

    # Create visualizer
    viz = OptiTrackVisualizer(
        csv_file=args.csv_file,
        start_time=args.start,
        end_time=args.end,
        loop=not args.no_loop,
        fps=args.fps,
        playback_speed=args.speed,
        save_path=args.save,
        show_axes=not args.no_axes
    )

    # Show or save animation
    viz.show()


if __name__ == '__main__':
    main()
