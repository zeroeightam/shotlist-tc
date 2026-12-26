"""shotlist_tc - timecode arithmetic and shot-list timing for film/video production.

Pure standard library. Supports non-drop and drop-frame timecode at any
integer or 23.976/29.97/59.94 rate.
"""

from .timecode import (
    TimecodeError,
    parse_timecode,
    format_timecode,
    is_drop_frame,
    frames_per_second,
)
from .shotlist import Shot, load_shotlist, build_schedule

__all__ = [
    "TimecodeError",
    "parse_timecode",
    "format_timecode",
    "is_drop_frame",
    "frames_per_second",
    "Shot",
    "load_shotlist",
    "build_schedule",
]
__version__ = "0.1.0"
