#!/usr/bin/env python3
"""
Motion Capture Data Source

This module implements a data source for OptiTrack motion capture data,
wrapping the loading and processing logic while providing a clean interface
for the visualization application.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from data_sources import VisualizableDataSource


class MocapDataSource(VisualizableDataSource):
    """
    Data source for OptiTrack motion capture CSV files.
    """

    def __init__(self, name: str = "Mocap Data"):
        """
        Initialize the mocap data source.

        Parameters:
        -----------
        name : str
            Human-readable name for this data source
        """
        super().__init__(name)
        self.capture_fps = 120.0
        self.total_frames = 0
        self.frames = None
        self.times = None
        self.markers_data = None
        self.num_markers = 0
        self.metadata = {}
        self.scatter = None
        self.ax = None
        self.bounds = None

    def load(self, path: str, **kwargs) -> bool:
        """
        Load mocap data from an OptiTrack CSV file.

        Parameters:
        -----------
        path : str
            Path to the OptiTrack CSV file
        **kwargs : dict
            Optional parameters (currently unused)

        Returns:
        --------
        bool
            True if loading was successful, False otherwise
        """
        try:
            print(f"Loading mocap data from {path}...")

            # Read the metadata from the first row
            with open(path, "r") as f:
                metadata_line = f.readline().strip()

            metadata = {}
            parts = metadata_line.split(",")
            for i in range(0, len(parts) - 1, 2):
                if i + 1 < len(parts):
                    metadata[parts[i]] = parts[i + 1]

            self.metadata = metadata
            self.capture_fps = float(metadata.get("Capture Frame Rate", 120))
            self.total_frames = int(metadata.get("Total Frames in Take", 0))

            print(f"  Capture FPS: {self.capture_fps}")
            print(f"  Total Frames: {self.total_frames}")

            # Read the actual data (skip the header rows)
            df = pd.read_csv(path, skiprows=7)

            # Get frame numbers and time
            self.frames = df["Frame"].values
            self.times = df["Time (Seconds)"].values

            # Extract X, Y, Z columns for all markers
            data_columns = df.columns[2:]  # Skip Frame and Time

            # Group columns into X, Y, Z triplets
            markers_data_list = []
            for i in range(0, len(data_columns), 3):
                if i + 2 < len(data_columns):
                    x_col = data_columns[i]
                    y_col = data_columns[i + 1]
                    z_col = data_columns[i + 2]

                    # Extract X, Y, Z data for this marker and swap Y and Z
                    # to make Z-X the ground plane (Y becomes vertical)
                    marker_data = df[[x_col, z_col, y_col]].values
                    markers_data_list.append(marker_data)

            self.num_markers = len(markers_data_list)
            print(f"  Number of markers: {self.num_markers}")

            # Convert to numpy array
            # Shape: (num_markers, num_frames, 3) -> (num_frames, num_markers, 3)
            self.markers_data = np.array(markers_data_list).transpose(1, 0, 2)

            # Calculate bounds for all valid (non-NaN) data
            valid_data = self.markers_data[~np.isnan(self.markers_data)]
            if len(valid_data) > 0:
                self.bounds = {
                    "x": (np.min(valid_data[::3]), np.max(valid_data[::3])),
                    "y": (np.min(valid_data[1::3]), np.max(valid_data[1::3])),
                    "z": (np.min(valid_data[2::3]), np.max(valid_data[2::3])),
                }
            else:
                self.bounds = {"x": (-1, 1), "y": (-1, 1), "z": (-1, 1)}

            self._is_loaded = True
            print("Mocap data loaded successfully!\n")
            return True

        except Exception as e:
            print(f"Error loading mocap data: {e}")
            self._is_loaded = False
            return False

    def get_frame_count(self) -> int:
        """Get the total number of frames."""
        return len(self.times) if self.times is not None else 0

    def get_fps(self) -> float:
        """Get the frames per second."""
        return self.capture_fps

    def get_duration(self) -> float:
        """Get the total duration in seconds."""
        if self.times is None or len(self.times) == 0:
            return 0.0
        return self.times[-1] - self.times[0]

    def get_frame_at_time(self, time: float) -> int:
        """Get the frame index corresponding to a given time."""
        if self.times is None:
            return 0
        return int(np.argmin(np.abs(self.times - time)))

    def get_time_at_frame(self, frame: int) -> float:
        """Get the time corresponding to a given frame index."""
        if self.times is None or frame < 0 or frame >= len(self.times):
            return 0.0
        return self.times[frame]

    def get_frame_data(self, frame: int) -> Optional[np.ndarray]:
        """
        Get the marker data for a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index

        Returns:
        --------
        np.ndarray or None
            Array of shape (num_markers, 3) containing X, Y, Z positions
        """
        if self.markers_data is None or frame < 0 or frame >= len(self.markers_data):
            return None
        return self.markers_data[frame]

    def get_data_type(self) -> str:
        """Get the type identifier for this data source."""
        return "mocap"

    def get_metadata(self) -> Dict[str, Any]:
        """Get metadata about this data source."""
        return {
            **self.metadata,
            "num_markers": self.num_markers,
            "capture_fps": self.capture_fps,
            "total_frames": self.total_frames,
            "duration": self.get_duration(),
            "bounds": self.bounds,
        }

    def create_visualization(self, ax) -> Any:
        """
        Create the initial 3D scatter plot visualization.

        Parameters:
        -----------
        ax : matplotlib 3D axis
            The axis to draw on

        Returns:
        --------
        dict
            Dictionary containing the scatter plot artist
        """
        self.ax = ax

        # Get first frame data
        first_frame = self.markers_data[0] if self.markers_data is not None else None

        if first_frame is not None:
            # Filter out NaN values for initial plot
            valid_mask = ~np.isnan(first_frame[:, 0])
            valid_positions = first_frame[valid_mask]

            # Create scatter plot (X, Z, Y order for ground plane on Z-X)
            self.scatter = ax.scatter(
                valid_positions[:, 0],
                valid_positions[:, 1],
                valid_positions[:, 2],
                c="red",
                marker="o",
                s=50,
                alpha=0.8,
                edgecolors="darkred",
                linewidths=0.5,
            )

            # Set axis limits based on data bounds
            if self.bounds:
                x_range = self.bounds["x"][1] - self.bounds["x"][0]
                y_range = self.bounds["y"][1] - self.bounds["y"][0]
                z_range = self.bounds["z"][1] - self.bounds["z"][0]
                max_range = max(x_range, y_range, z_range)

                x_mid = (self.bounds["x"][0] + self.bounds["x"][1]) / 2
                y_mid = (self.bounds["y"][0] + self.bounds["y"][1]) / 2
                z_mid = (self.bounds["z"][0] + self.bounds["z"][1]) / 2

                ax.set_xlim(x_mid - max_range / 2, x_mid + max_range / 2)
                ax.set_ylim(y_mid - max_range / 2, y_mid + max_range / 2)
                ax.set_zlim(z_mid - max_range / 2, z_mid + max_range / 2)

        # Set labels (Z-X is ground plane, Y is vertical)
        ax.set_xlabel("X (mm)")
        ax.set_ylabel("Z (mm)")
        ax.set_zlabel("Y (mm)")
        ax.set_title(f"{self.name} - Frame 0")

        # Set initial view angle
        ax.view_init(elev=20, azim=45)

        return {"scatter": self.scatter, "ax": ax}

    def update_visualization(self, frame: int, artists: Any) -> None:
        """
        Update the visualization for a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index to visualize
        artists : dict
            Dictionary containing the scatter plot artist
        """
        if self.markers_data is None or frame < 0 or frame >= len(self.markers_data):
            return

        frame_data = self.markers_data[frame]

        # Filter out NaN values
        valid_mask = ~np.isnan(frame_data[:, 0])
        valid_positions = frame_data[valid_mask]

        if self.scatter is not None and len(valid_positions) > 0:
            # Update scatter plot positions
            self.scatter._offsets3d = (
                valid_positions[:, 0],
                valid_positions[:, 1],
                valid_positions[:, 2],
            )

        # Update title with frame info
        if self.ax is not None:
            time = self.get_time_at_frame(frame)
            self.ax.set_title(
                f"{self.name} - Frame {self.frames[frame]} | "
                f"Time: {time:.2f}s | Markers: {len(valid_positions)}"
            )

    def get_visualization_config(self) -> Dict[str, Any]:
        """Get configuration for the visualization."""
        return {
            "projection": "3d",
            "aspect": "auto",
            "title": self.name,
            "interactive": True,
        }

    def get_marker_count_at_frame(self, frame: int) -> int:
        """
        Get the number of valid (non-NaN) markers at a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index

        Returns:
        --------
        int
            Number of valid markers
        """
        frame_data = self.get_frame_data(frame)
        if frame_data is None:
            return 0
        valid_mask = ~np.isnan(frame_data[:, 0])
        return int(np.sum(valid_mask))

    def get_bounds(self) -> Optional[Dict[str, Tuple[float, float]]]:
        """
        Get the spatial bounds of the mocap data.

        Returns:
        --------
        dict or None
            Dictionary with 'x', 'y', 'z' keys, each containing (min, max) tuples
        """
        return self.bounds
