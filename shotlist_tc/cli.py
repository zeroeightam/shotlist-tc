"""Command line interface for shotlist_tc."""

from __future__ import annotations

import argparse
import csv
import sys

from .shotlist import build_schedule, load_shotlist, write_csv
from .timecode import (
    TimecodeError,
    add_timecode,
    duration_to_frames,
    format_timecode,
    frames_to_seconds,
    parse_timecode,
)


def _cmd_tc(args: argparse.Namespace) -> int:
    value = args.timecode
    if args.add:
        print(add_timecode(value, args.add, args.fps))
        return 0
    frames = parse_timecode(value, args.fps, drop_frame=args.drop_frame)
    if args.frames:
        print(frames)
    elif args.seconds:
        print("%.3f" % frames_to_seconds(frames, args.fps))
    else:
        print(format_timecode(frames, args.fps, args.drop_frame))
    return 0


def _cmd_duration(args: argparse.Namespace) -> int:
    frames = duration_to_frames(args.duration, args.fps)
    print(format_timecode(frames, args.fps, args.drop_frame))
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    shots = load_shotlist(args.input, args.fps, args.offset)
    schedule = build_schedule(shots, args.fps, args.drop_frame)
    if args.output and args.output != "-":
        with open(args.output, "w", newline="", encoding="utf-8") as handle:
            write_csv(schedule, handle)
    else:
        write_csv(schedule, sys.stdout)
    if args.summary:
        print(
            "%d shots, total %s (%ss) at %s fps"
            % (
                schedule["shot_count"],
                schedule["total_tc"],
                schedule["total_seconds"],
                schedule["fps"],
            ),
            file=sys.stderr,
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shotlist-tc",
        description="Timecode arithmetic and shot-list timing for film/video.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    tc = sub.add_parser("tc", help="convert or add timecodes")
    tc.add_argument("timecode", help="HH:MM:SS:FF or HH:MM:SS;FF (drop-frame)")
    tc.add_argument("--fps", type=float, default=24, help="frame rate (default 24)")
    tc.add_argument("--add", help="duration to add (timecode or seconds)")
    tc.add_argument("--frames", action="store_true", help="print frame count")
    tc.add_argument("--seconds", action="store_true", help="print seconds")
    tc.add_argument(
        "--drop-frame",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="force non-drop (--no-drop-frame) or drop-frame",
    )
    tc.set_defaults(func=_cmd_tc)

    dur = sub.add_parser("duration", help="convert a duration in seconds to timecode")
    dur.add_argument("duration", help="duration in seconds, e.g. 4.5 or 90")
    dur.add_argument("--fps", type=float, default=24)
    dur.add_argument("--drop-frame", action=argparse.BooleanOptionalAction, default=None)
    dur.set_defaults(func=_cmd_duration)

    build = sub.add_parser("build", help="annotate a CSV shot list with timecodes")
    build.add_argument("input", help="input CSV with shot, description, duration")
    build.add_argument("-o", "--output", help="output CSV (default stdout)")
    build.add_argument("--fps", type=float, default=24)
    build.add_argument("--offset", default="00:00:00:00", help="first timecode of the sequence")
    build.add_argument("--summary", action="store_true", help="print a total to stderr")
    build.add_argument("--drop-frame", action=argparse.BooleanOptionalAction, default=None)
    build.set_defaults(func=_cmd_build)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (TimecodeError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
