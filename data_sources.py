#!/usr/bin/env python3
"""
Abstract Data Source Module

This module provides base classes for different types of data sources
that can be visualized in the application. This allows for extensibility
to support mocap, image sequences, RGBD data, and other time-series data.
"""

from abc import ABC, abstractmethod
from typing import Optional, Tuple, Any, Dict, List
import numpy as np


class DataSource(ABC):
    """
    Abstract base class for all data sources.

    Each data source manages its own data loading, time synchronization,
    and provides a consistent interface for the UI to interact with.
    """

    def __init__(self, name: str):
        """
        Initialize the data source.

        Parameters:
        -----------
        name : str
            Human-readable name for this data source
        """
        self.name = name
        self._current_frame = 0
        self._is_loaded = False

    @abstractmethod
    def load(self, path: str, **kwargs) -> bool:
        """
        Load data from the specified path.

        Parameters:
        -----------
        path : str
            Path to the data file or directory
        **kwargs : dict
            Additional parameters specific to the data source type

        Returns:
        --------
        bool
            True if loading was successful, False otherwise
        """
        pass

    @abstractmethod
    def get_frame_count(self) -> int:
        """
        Get the total number of frames in this data source.

        Returns:
        --------
        int
            Total number of frames
        """
        pass

    @abstractmethod
    def get_fps(self) -> float:
        """
        Get the frames per second for this data source.

        Returns:
        --------
        float
            Frames per second
        """
        pass

    @abstractmethod
    def get_duration(self) -> float:
        """
        Get the total duration in seconds.

        Returns:
        --------
        float
            Duration in seconds
        """
        pass

    @abstractmethod
    def get_frame_at_time(self, time: float) -> int:
        """
        Get the frame index corresponding to a given time.

        Parameters:
        -----------
        time : float
            Time in seconds

        Returns:
        --------
        int
            Frame index
        """
        pass

    @abstractmethod
    def get_time_at_frame(self, frame: int) -> float:
        """
        Get the time corresponding to a given frame index.

        Parameters:
        -----------
        frame : int
            Frame index

        Returns:
        --------
        float
            Time in seconds
        """
        pass

    @abstractmethod
    def get_frame_data(self, frame: int) -> Any:
        """
        Get the data for a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index

        Returns:
        --------
        Any
            Frame data (type depends on the data source)
        """
        pass

    @abstractmethod
    def get_data_type(self) -> str:
        """
        Get the type identifier for this data source.

        Returns:
        --------
        str
            Data type identifier (e.g., 'mocap', 'image', 'rgbd')
        """
        pass

    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """
        Get metadata about this data source.

        Returns:
        --------
        dict
            Dictionary containing metadata
        """
        pass

    def is_loaded(self) -> bool:
        """
        Check if data has been successfully loaded.

        Returns:
        --------
        bool
            True if data is loaded, False otherwise
        """
        return self._is_loaded

    def set_current_frame(self, frame: int) -> None:
        """
        Set the current frame index.

        Parameters:
        -----------
        frame : int
            Frame index to set
        """
        if 0 <= frame < self.get_frame_count():
            self._current_frame = frame

    def get_current_frame(self) -> int:
        """
        Get the current frame index.

        Returns:
        --------
        int
            Current frame index
        """
        return self._current_frame

    def get_time_range(self) -> Tuple[float, float]:
        """
        Get the time range for this data source.

        Returns:
        --------
        tuple
            (start_time, end_time) in seconds
        """
        return (0.0, self.get_duration())

    def get_frame_range(self) -> Tuple[int, int]:
        """
        Get the frame range for this data source.

        Returns:
        --------
        tuple
            (start_frame, end_frame)
        """
        return (0, self.get_frame_count() - 1)


class VisualizableDataSource(DataSource):
    """
    Extended data source that can be visualized in a matplotlib canvas.
    """

    @abstractmethod
    def create_visualization(self, ax) -> Any:
        """
        Create the initial visualization on the given matplotlib axis.

        Parameters:
        -----------
        ax : matplotlib axis
            The axis to draw on

        Returns:
        --------
        Any
            Artists or handles needed for updating the visualization
        """
        pass

    @abstractmethod
    def update_visualization(self, frame: int, artists: Any) -> None:
        """
        Update the visualization for a specific frame.

        Parameters:
        -----------
        frame : int
            Frame index to visualize
        artists : Any
            The artists/handles returned from create_visualization
        """
        pass

    @abstractmethod
    def get_visualization_config(self) -> Dict[str, Any]:
        """
        Get configuration for the visualization (e.g., 3D vs 2D, aspect ratio).

        Returns:
        --------
        dict
            Configuration dictionary
        """
        pass


class DataSourceManager:
    """
    Manages multiple data sources and keeps them synchronized.
    """

    def __init__(self):
        """Initialize the data source manager."""
        self.data_sources: List[DataSource] = []
        self._primary_source: Optional[DataSource] = None

    def add_data_source(self, source: DataSource) -> None:
        """
        Add a data source to the manager.

        Parameters:
        -----------
        source : DataSource
            The data source to add
        """
        self.data_sources.append(source)
        if self._primary_source is None and source.is_loaded():
            self._primary_source = source

    def remove_data_source(self, source: DataSource) -> None:
        """
        Remove a data source from the manager.

        Parameters:
        -----------
        source : DataSource
            The data source to remove
        """
        if source in self.data_sources:
            self.data_sources.remove(source)
            if self._primary_source == source:
                self._primary_source = (
                    self.data_sources[0] if self.data_sources else None
                )

    def set_primary_source(self, source: DataSource) -> None:
        """
        Set the primary data source (used for timeline).

        Parameters:
        -----------
        source : DataSource
            The data source to set as primary
        """
        if source in self.data_sources:
            self._primary_source = source

    def get_primary_source(self) -> Optional[DataSource]:
        """
        Get the primary data source.

        Returns:
        --------
        DataSource or None
            The primary data source, or None if no sources
        """
        return self._primary_source

    def get_all_sources(self) -> List[DataSource]:
        """
        Get all data sources.

        Returns:
        --------
        list
            List of all data sources
        """
        return self.data_sources.copy()

    def synchronize_to_time(self, time: float) -> None:
        """
        Synchronize all data sources to a specific time.

        Parameters:
        -----------
        time : float
            Time in seconds
        """
        for source in self.data_sources:
            if source.is_loaded():
                frame = source.get_frame_at_time(time)
                source.set_current_frame(frame)

    def synchronize_to_frame(
        self, frame: int, reference_source: Optional[DataSource] = None
    ) -> None:
        """
        Synchronize all data sources to a frame in the reference source.

        Parameters:
        -----------
        frame : int
            Frame index in the reference source
        reference_source : DataSource, optional
            The reference source (defaults to primary source)
        """
        if reference_source is None:
            reference_source = self._primary_source

        if reference_source is None or not reference_source.is_loaded():
            return

        time = reference_source.get_time_at_frame(frame)
        self.synchronize_to_time(time)

    def get_common_time_range(self) -> Optional[Tuple[float, float]]:
        """
        Get the time range that overlaps all loaded data sources.

        Returns:
        --------
        tuple or None
            (start_time, end_time) or None if no sources loaded
        """
        loaded_sources = [s for s in self.data_sources if s.is_loaded()]
        if not loaded_sources:
            return None

        start_times = [s.get_time_range()[0] for s in loaded_sources]
        end_times = [s.get_time_range()[1] for s in loaded_sources]

        return (max(start_times), min(end_times))
