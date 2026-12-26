"""SMPTE timecode parsing, formatting and conversion to/from frame counts.

Drop-frame is indicated by a semicolon before the frame field (HH:MM:SS;FF),
which is the SMPTE convention. Drop-frame is only valid for 29.97 (nominal 30)
and 59.94 (nominal 60); 23.976 and integer rates are always non-drop.
"""

from __future__ import annotations

RATE_TABLE = {
    23.976: 24,
    24: 24,
    25: 25,
    29.97: 30,
    30: 30,
    50: 50,
    59.94: 60,
    60: 60,
}

DROP_FRAME_RATES = {29.97, 59.94}


class TimecodeError(ValueError):
    """Raised for malformed timecode or incompatible rate/spec combinations."""


def frames_per_second(fps: float) -> int:
    """Return the integer nominal frame rate used for timecode arithmetic."""
    try:
        return RATE_TABLE[float(fps)]
    except KeyError:
        raise TimecodeError(
            "unsupported frame rate %r (supported: %s)"
            % (fps, ", ".join(str(r) for r in sorted(RATE_TABLE)))
        ) from None


def is_drop_frame(fps: float) -> bool:
    """True when the rate uses 29.97/59.94 drop-frame timecode."""
    return float(fps) in DROP_FRAME_RATES


def _real_fps(fps: float) -> float:
    f = float(fps)
    if f == 29.97:
        return 30000 / 1001
    if f == 59.94:
        return 60000 / 1001
    if f == 23.976:
        return 24000 / 1001
    return f


def parse_timecode(tc: str, fps: float, drop_frame: bool | None = None) -> int:
    """Convert a timecode string into an absolute frame count from 00:00:00;00.

    `drop_frame=None` infers drop-frame from the separator (';' means drop).
    Passing a bool forces the mode and validates it against the rate.
    """
    fps = float(fps)
    nominal = frames_per_second(fps)
    if not isinstance(tc, str) or not tc.strip():
        raise TimecodeError("empty timecode")
    text = tc.strip()
    sep = None
    for candidate in (";", ":", "."):
        if candidate in text[2:]:
            sep = candidate
            break
    parts = text.replace(";", ":").replace(".", ":").replace(",", ":").split(":")
    if len(parts) != 4 or not all(p.strip().isdigit() for p in parts):
        raise TimecodeError("malformed timecode %r (expected HH:MM:SS:FF)" % tc)
    hh, mm, ss, ff = (int(p) for p in parts)
    if mm > 59 or ss > 59 or ff >= nominal:
        raise TimecodeError("timecode %r out of range for %s fps" % (tc, fps))
    if drop_frame is None:
        drop_frame = sep == ";"

    frames = (((hh * 60 + mm) * 60) + ss) * nominal + ff
    if drop_frame:
        if fps not in DROP_FRAME_RATES:
            raise TimecodeError(
                "drop-frame requested for %.3f fps; only 29.97 and 59.94 use it" % fps
            )
        # A minute that is not a multiple of 10 skips the first 2 (or 4) frames.
        drop = round(nominal * 0.066666)  # 2 @ 29.97, 4 @ 59.94
        if mm % 10 != 0 and ss == 0 and ff < drop:
            raise TimecodeError("%r does not exist in drop-frame timecode" % tc)
        total = frames - drop * (hh * 60 + mm - (hh * 60 + mm) // 10)
        return total
    return frames


def format_timecode(frames: int, fps: float, drop_frame: bool | None = None) -> str:
    """Convert an absolute frame count into a timecode string."""
    fps = float(fps)
    nominal = frames_per_second(fps)
    if frames < 0:
        raise TimecodeError("negative frame count")
    if drop_frame is None:
        drop_frame = is_drop_frame(fps)
    if drop_frame and fps not in DROP_FRAME_RATES:
        raise TimecodeError("drop-frame format is only valid for 29.97 and 59.94 fps")

    if drop_frame:
        # Standard conversion (David Heidelberger): add back the frame numbers
        # that drop-frame skips at the start of every minute not divisible by 10.
        drop = round(nominal * 0.066666)  # 2 @ 29.97, 4 @ 59.94
        frames_per_minute = nominal * 60 - drop
        frames_per_10_minutes = nominal * 600 - 9 * drop
        ten_minute_blocks, remainder = divmod(frames, frames_per_10_minutes)
        if remainder > drop:
            frames += drop * 9 * ten_minute_blocks
            frames += drop * ((remainder - drop) // frames_per_minute)
        else:
            frames += drop * 9 * ten_minute_blocks

    ff = frames % nominal
    total_seconds = frames // nominal
    ss = total_seconds % 60
    total_minutes = total_seconds // 60
    mm = total_minutes % 60
    hh = total_minutes // 60
    sep = ";" if drop_frame else ":"
    return "%02d:%02d:%02d%s%02d" % (hh, mm, ss, sep, ff)


def duration_to_frames(value: str | float | int, fps: float) -> int:
    """Parse a duration given as a timecode string or as seconds (e.g. '4.5')."""
    if isinstance(value, (int, float)):
        return int(round(float(value) * _real_fps(fps)))
    text = str(value).strip()
    if ":" in text or ";" in text:
        return parse_timecode(text, fps)
    try:
        seconds = float(text)
    except ValueError:
        raise TimecodeError("unreadable duration %r" % value) from None
    if seconds < 0:
        raise TimecodeError("negative duration %r" % value)
    return int(round(seconds * _real_fps(fps)))


def frames_to_seconds(frames: int, fps: float) -> float:
    return frames / _real_fps(fps)


def seconds_to_timecode(seconds: float, fps: float, drop_frame: bool | None = None) -> str:
    return format_timecode(int(round(seconds * _real_fps(fps))), fps, drop_frame)


def add_timecode(tc: str, delta: str | float, fps: float) -> str:
    """Add a duration (timecode or seconds) to a timecode and return the sum."""
    base = parse_timecode(tc, fps)
    return format_timecode(base + duration_to_frames(delta, fps), fps)
