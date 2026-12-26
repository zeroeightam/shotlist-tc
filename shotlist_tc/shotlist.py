"""Shot-list handling: read a CSV shot list and compute cumulative timecodes.

Accepted CSV columns (header row required, extra columns are kept as-is):

    shot, description, duration   # duration may be seconds ("4.5") or timecode
    or
    shot, description, start_tc   # explicit source in-points; gaps are allowed

A `duration` column is the common case for a paper edit / shot list where the
goal is the running length of each shot in the assembled sequence.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .timecode import (
    TimecodeError,
    duration_to_frames,
    format_timecode,
    frames_to_seconds,
    parse_timecode,
)


@dataclass
class Shot:
    shot: str
    description: str = ""
    in_frame: int = 0
    out_frame: int = 0
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def duration_frames(self) -> int:
        return max(0, self.out_frame - self.in_frame)


def _read_rows(source: str | Path | io.TextIOBase) -> list[dict[str, str]]:
    if isinstance(source, io.TextIOBase):
        reader = csv.DictReader(source)
        return [dict(r) for r in reader]
    path = Path(source)
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return [dict(r) for r in csv.DictReader(handle)]


def load_shotlist(
    source: str | Path | io.TextIOBase,
    fps: float,
    start_offset: str | int = 0,
) -> list[Shot]:
    """Load a shot list and return shots with absolute in/out frame numbers.

    `start_offset` is the first timecode of the sequence (frames or a timecode
    string); it defaults to 00:00:00:00.
    """
    rows = _read_rows(source)
    if not rows:
        raise TimecodeError("shot list is empty")
    header = {h.strip().lower() for h in rows[0] if h}
    if "shot" not in header:
        raise TimecodeError("shot list needs a 'shot' column")
    if "duration" not in header and "start_tc" not in header:
        raise TimecodeError("shot list needs a 'duration' or 'start_tc' column")

    if isinstance(start_offset, str):
        cursor = parse_timecode(start_offset, fps)
    else:
        cursor = int(start_offset)

    shots: list[Shot] = []
    for index, raw in enumerate(rows, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        shot_id = row.get("shot", "")
        if not shot_id and not row.get("description"):
            continue  # skip blank separator rows
        if "start_tc" in row and row["start_tc"]:
            start = parse_timecode(row["start_tc"], fps)
            length = duration_to_frames(row["duration"], fps) if row.get("duration") else 0
            end = start + length
        else:
            if not row.get("duration"):
                raise TimecodeError("row %d: missing duration for shot %r" % (index, shot_id))
            start = cursor
            end = start + duration_to_frames(row["duration"], fps)
        known = {"shot", "description", "duration", "start_tc"}
        extra = {k: v for k, v in row.items() if k not in known and v}
        shots.append(Shot(shot_id, row.get("description", ""), start, end, extra))
        cursor = max(cursor, end)
    return shots


def build_schedule(
    shots: Iterable[Shot],
    fps: float,
    drop_frame: bool | None = None,
) -> dict:
    """Compute running totals and formatted timecodes for a list of shots."""
    rows = []
    total = 0
    for shot in shots:
        length = shot.duration_frames
        total += length
        rows.append(
            {
                "shot": shot.shot,
                "description": shot.description,
                "in_tc": format_timecode(shot.in_frame, fps, drop_frame),
                "out_tc": format_timecode(shot.out_frame, fps, drop_frame),
                "duration_tc": format_timecode(length, fps, drop_frame),
                "duration_seconds": round(frames_to_seconds(length, fps), 3),
                "cumulative_tc": format_timecode(total, fps, drop_frame),
            }
        )
    return {
        "fps": float(fps),
        "shot_count": len(rows),
        "total_frames": total,
        "total_seconds": round(frames_to_seconds(total, fps), 3),
        "total_tc": format_timecode(total, fps, drop_frame),
        "shots": rows,
    }


def write_csv(schedule: dict, handle) -> None:
    """Write a schedule as CSV (suitable for spreadsheets and paper edits)."""
    fields = [
        "shot",
        "description",
        "in_tc",
        "out_tc",
        "duration_tc",
        "duration_seconds",
        "cumulative_tc",
    ]
    writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in schedule["shots"]:
        writer.writerow(row)
