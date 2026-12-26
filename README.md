# shotlist-tc

Timecode arithmetic and shot-list timing for film and video production. Pure standard library, no dependencies.

Shot lists are usually kept in a spreadsheet, where duration is written in seconds or as a timecode and the running
position of each shot is calculated by a chain of cell formulas that break as soon as a row is inserted. `shotlist-tc`
does the arithmetic properly: SMPTE timecode parsing and formatting (including 29.97 / 59.94 drop-frame), cumulative
in/out timecodes for a sequence, and CSV output that opens straight back in a spreadsheet.

## Install

```sh
pip install .
```

or run straight from a checkout with `python -m shotlist_tc`.

## Command line

```sh
# what frame is 00:01:00;02 at 29.97 drop-frame?
shotlist-tc tc "00:01:00;02" --fps 29.97 --frames        # 1800

# add a duration (timecode or plain seconds) to a timecode
shotlist-tc tc "01:00:00:00" --fps 24 --add 4.5          # 01:00:04:12

# seconds -> timecode
shotlist-tc duration 90 --fps 25                         # 00:01:30:00

# annotate a shot list: cumulative in/out timecodes plus per-shot and total durations
shotlist-tc build examples/drawn_in_captivity.csv --fps 25 -o out.csv --summary
```

Input CSV needs a `shot` column and either a `duration` column (seconds like `4.5`, or a timecode like `00:00:03:00`)
or a `start_tc` column for lists that carry explicit source in-points. Output columns: `shot, description, in_tc,
out_tc, duration_tc, duration_seconds, cumulative_tc`.

## Library

```python
from shotlist_tc import parse_timecode, format_timecode, load_shotlist, build_schedule

parse_timecode("00:01:00;02", 29.97)        # 1800  (drop-frame inferred from the ';')
format_timecode(1800, 29.97)                # '00:01:00;02'
format_timecode(24 * 3600, 24)              # '01:00:00:00'

shots = load_shotlist("shotlist.csv", 24)
schedule = build_schedule(shots, 24)
schedule["total_tc"]                        # '00:00:22:18'
```

Supported rates: 23.976, 24, 25, 29.97, 30, 50, 59.94, 60. Drop-frame is valid for 29.97 and 59.94 only; a
non-existent drop-frame timecode such as `00:01:00;00` raises `TimecodeError` instead of silently rounding.

## Tests

```sh
python -m unittest discover -s tests
```

## License

MIT. See `LICENSE`.
