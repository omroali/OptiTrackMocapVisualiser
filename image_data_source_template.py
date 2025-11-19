#!/usr/bin/env python3
"""
Image Data Source Template

This is a template/example implementation for adding image sequence support
to the mocap visualizer. This demonstrates the extensibility of the architecture.

To use this:
1. Install additional dependencies: pip install opencv-python pillow
2. Uncomment the implementation below
3. Add a menu item in main_window.py to load image sequences
4. Test with your image data

This file is provided as a reference and is not yet integrated into the main application.
"""

from data_sources import VisualizableDataSource
from typing import Optional, Dict, Any, List
from pathlib import Path
import numpy as np

# Uncomment these when ready to use
# import cv2
# from PIL import Image


class ImageSequenceDataSource(VisualizableDataSource):
    """
    Data source for image sequences (video frames, time-lapse, etc.).

    Supports:
    - Directory of numbered images (img_0001.jpg, img_0002.jpg, etc.)
    - Common formats: JPG, PNG, BMP, TIFF
    - Configurable FPS
    - Optional frame range selection

    Example usage:
    >>> source = ImageSequenceDataSource("My Video Frames")
    >>> source.load("/path/to/images", fps=30.0)
    >>> frame_data = source.get_frame_data(0)  # Returns numpy array
    """

    def __init__(self, name: str = "Image Sequence"):
        """
        Initialize the image sequence data source.

        Parameters:
        -----------
        name : str
            Human-readable name for this data source
        """
        super().__init__(name)
        self.image_paths: List[Path] = []
        self.fps = 30.0
        self.img_artist = None
        self.ax = None
        self._current_image = None

    def load(
        self, path: str, fps: float = 30.0, extensions: List[str] = None, **kwargs
    ) -> bool:
        """
        Load image sequence from directory.

        Parameters:
        -----------
        path : str
            Path to directory containing image sequence
        fps : float
            Frames per second for playback (default: 30.0)
        extensions : list of str, optional
            Image file extensions to load (default: ['jpg', 'jpeg', 'png', 'bmp'])
        **kwargs : dict
            Additional parameters:
            - start_frame: int - First frame to load
            - end_frame: int - Last frame to load
            - pattern: str - Glob pattern for filtering files

        Returns:
        --------
        bool
            True if loading was successful, False otherwise
        """
        try:
            print(f"Loading image sequence from {path}...")

            directory = Path(path)
            if not directory.exists() or not directory.is_dir():
                print(f"Error: {path} is not a valid directory")
                return False

            # Default extensions
            if extensions is None:
                extensions = ["jpg", "jpeg", "png", "bmp", "tiff", "tif"]

            # Collect all image files
            image_files = []
            for ext in extensions:
                image_files.extend(directory.glob(f"*.{ext}"))
                image_files.extend(directory.glob(f"*.{ext.upper()}"))

            # Sort by filename (numerical or lexicographical)
            self.image_paths = sorted(image_files)

            if not self.image_paths:
                print(f"Error: No image files found in {path}")
                return False

            # Apply frame range if specified
            start_frame = kwargs.get("start_frame", 0)
            end_frame = kwargs.get("end_frame", len(self.image_paths))
            self.image_paths = self.image_paths[start_frame:end_frame]

            self.fps = fps

            print(f"  Loaded {len(self.image_paths)} images")
            print(f"  FPS: {self.fps}")
            print(f"  Duration: {self.get_duration():.2f}s")

            # Test load first image
            first_img = self._load_image(0)
            if first_img is not None:
                print(f"  Image shape: {first_img.shape}")
                self._is_loaded = True
                return True
            else:
                print("Error: Could not load first image")
                return False

        except Exception as e:
            print(f"Error loading image sequence: {e}")
            self._is_loaded = False
            return False

    def _load_image(self, frame: int) -> Optional[np.ndarray]:
        """
        Load a single image from disk.

        Parameters:
        -----------
        frame : int
            Frame index

        Returns:
        --------
        np.ndarray or None
            Image as numpy array (RGB format) or None if error
        """
        if not self._is_loaded or frame < 0 or frame >= len(self.image_paths):
            return None

        try:
            # TODO: Uncomment when opencv-python is installed
            # img = cv2.imread(str(self.image_paths[frame]))
            # if img is not None:
            #     return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            # Alternative using PIL:
            # from PIL import Image
            # img = Image.open(self.image_paths[frame])
            # return np.array(img)

            # Placeholder for when dependencies are not installed
            print("Warning: Image loading requires opencv-python or pillow")
            print("Install with: pip install opencv-python")
            return None

        except Exception as e:
            print(f"Error loading image frame {frame}: {e}")
            return None

    def get_frame_count(self) -> int:
        """Get the total number of frames."""
        return len(self.image_paths)

    def get_fps(self) -> float:
        """Get the frames per second."""
        return self.fps

    def get_duration(self) -> float:
        """Get the total duration in seconds."""
        if not self._is_loaded:
            return 0.0
        return len(self.image_paths) / self.fps

    def get_frame_at_time(self, time: float) -> int:
        """Get the frame index corresponding to a given time."""
        frame = int(time * self.fps)
        return max(0, min(frame, len(self.image_paths) - 1))

    def get_time_at_frame(self, frame: int) -> float:
        """Get the time corresponding to a given frame index."""
        if frame < 0 or frame >= len(self.image_paths):
            return 0.0
        return frame / self.fps

    def get_frame_data(self, frame: int) -> Optional[np.ndarray]:
        """
        Get the image data for a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index

        Returns:
        --------
        np.ndarray or None
            Image as numpy array (H, W, 3) in RGB format
        """
        return self._load_image(frame)

    def get_data_type(self) -> str:
        """Get the type identifier for this data source."""
        return "image_sequence"

    def get_metadata(self) -> Dict[str, Any]:
        """Get metadata about this data source."""
        metadata = {
            "num_images": len(self.image_paths),
            "fps": self.fps,
            "duration": self.get_duration(),
            "directory": str(self.image_paths[0].parent) if self.image_paths else None,
        }

        # Add image dimensions if available
        if self._is_loaded:
            first_img = self._load_image(0)
            if first_img is not None:
                metadata["width"] = first_img.shape[1]
                metadata["height"] = first_img.shape[0]
                metadata["channels"] = (
                    first_img.shape[2] if len(first_img.shape) > 2 else 1
                )

        return metadata

    def create_visualization(self, ax) -> Any:
        """
        Create the initial image visualization.

        Parameters:
        -----------
        ax : matplotlib axis
            The axis to draw on (should be 2D)

        Returns:
        --------
        dict
            Dictionary containing the image artist
        """
        self.ax = ax

        # Load first frame
        first_img = self._load_image(0)

        if first_img is not None:
            # Display image
            self.img_artist = ax.imshow(first_img, aspect="auto")
            ax.axis("off")  # Hide axes for cleaner look
            ax.set_title(f"{self.name} - Frame 0")

            self._current_image = first_img

            return {"image": self.img_artist, "ax": ax}

        return None

    def update_visualization(self, frame: int, artists: Any) -> None:
        """
        Update the visualization for a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index to visualize
        artists : dict
            Dictionary containing the image artist
        """
        if not self._is_loaded or artists is None:
            return

        img = self._load_image(frame)

        if img is not None and "image" in artists:
            # Update image data
            artists["image"].set_data(img)
            self._current_image = img

            # Update title
            if self.ax is not None:
                time = self.get_time_at_frame(frame)
                self.ax.set_title(f"{self.name} - Frame {frame} | Time: {time:.2f}s")

    def get_visualization_config(self) -> Dict[str, Any]:
        """Get configuration for the visualization."""
        return {
            "projection": "rectilinear",  # 2D plot for images
            "aspect": "auto",
            "title": self.name,
            "interactive": True,
        }


class RGBDDataSource(VisualizableDataSource):
    """
    Data source for RGBD (RGB + Depth) data.

    This is a template for future RGBD support. RGBD data combines
    color images with depth information, typically from sensors like:
    - Intel RealSense
    - Microsoft Kinect
    - Azure Kinect
    - iPhone LiDAR

    Features to implement:
    - Load RGB and depth image pairs
    - Point cloud generation from depth
    - Color-mapped depth visualization
    - 3D point cloud rendering
    - Synchronized with mocap data

    Example structure:
    ```
    rgbd_data/
        rgb/
            frame_0000.jpg
            frame_0001.jpg
        depth/
            frame_0000.png  # 16-bit depth
            frame_0001.png
        intrinsics.txt      # Camera calibration
    ```
    """

    def __init__(self, name: str = "RGBD Data"):
        """Initialize the RGBD data source."""
        super().__init__(name)
        self.rgb_paths: List[Path] = []
        self.depth_paths: List[Path] = []
        self.intrinsics = None
        self.fps = 30.0
        # TODO: Add point cloud storage and visualization

    def load(self, path: str, **kwargs) -> bool:
        """
        Load RGBD data from directory.

        Expected structure:
        - path/rgb/*.jpg - Color images
        - path/depth/*.png - Depth images (16-bit)
        - path/intrinsics.txt - Camera parameters
        """
        # TODO: Implement RGBD loading
        print("RGBD data source is a template for future implementation")
        return False

    def get_frame_count(self) -> int:
        return len(self.rgb_paths)

    def get_fps(self) -> float:
        return self.fps

    def get_duration(self) -> float:
        return self.get_frame_count() / self.fps if self.fps > 0 else 0.0

    def get_frame_at_time(self, time: float) -> int:
        return int(time * self.fps)

    def get_time_at_frame(self, frame: int) -> float:
        return frame / self.fps

    def get_frame_data(self, frame: int) -> Optional[Dict[str, np.ndarray]]:
        """
        Get RGB and depth data for a frame.

        Returns:
        --------
        dict or None
            {"rgb": rgb_array, "depth": depth_array, "points": point_cloud}
        """
        # TODO: Implement frame data retrieval
        return None

    def get_data_type(self) -> str:
        return "rgbd"

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "num_frames": len(self.rgb_paths),
            "fps": self.fps,
            "has_intrinsics": self.intrinsics is not None,
        }

    def create_visualization(self, ax) -> Any:
        """Create point cloud or depth visualization."""
        # TODO: Implement 3D point cloud visualization
        return None

    def update_visualization(self, frame: int, artists: Any) -> None:
        """Update point cloud for given frame."""
        # TODO: Implement visualization update
        pass

    def get_visualization_config(self) -> Dict[str, Any]:
        return {
            "projection": "3d",  # 3D for point cloud
            "aspect": "auto",
        }


# Example usage (commented out until dependencies are installed):
"""
if __name__ == "__main__":
    # Test image sequence loading
    source = ImageSequenceDataSource("Test Images")

    # Load from directory
    if source.load("path/to/images", fps=30.0):
        print(f"Loaded {source.get_frame_count()} frames")
        print(f"Duration: {source.get_duration():.2f}s")

        # Get first frame
        img = source.get_frame_data(0)
        if img is not None:
            print(f"Image shape: {img.shape}")
            print(f"Image dtype: {img.dtype}")
"""
