#!/usr/bin/env python3
"""A buffer in memory between two programs of a pipe.

  writer | pipe_buffer.py --size 8G | reader

What comes in goes out, byte for byte and in the same order; nothing is read,
changed or left out. A pipe of the system holds 64 kB: a program that writes
stands still while the next one is busy with something else than reading. The
aligner reads its reads in large portions and does nothing else while it
reads, so the program before it waits while the aligner aligns, and the
aligner waits while the program before it catches up. With room for one or
two portions in between both go on.

It ends with an error when the program after it has gone, so that a pipe with
`set -o pipefail` stops as it would without it, and it writes what it held at
most to the log.
"""
import argparse
import collections
import fcntl
import os
import sys
import threading

__version__ = "0.1.0"

CHUNK = 1 << 20
UNITS = {"K": 1 << 10, "M": 1 << 20, "G": 1 << 30}


def size_of(text) -> int:
    text = text.strip().upper()
    unit = UNITS.get(text[-1:], 1)
    number = text[:-1] if text[-1:] in UNITS else text
    if not number.isdigit() or int(number) == 0:
        raise argparse.ArgumentTypeError(f"not a size: {text!r} (examples: 512M, 8G)")
    return int(number) * unit


def widen(fd) -> None:
    """A larger pipe where the system allows it; a file or a refusal changes nothing."""
    try:
        fcntl.fcntl(fd, getattr(fcntl, "F_SETPIPE_SZ", 1031), CHUNK)
    except OSError:
        pass


def pump(source, target, limit) -> tuple:
    """Copies the descriptor source to target through at most limit bytes of memory: (bytes, the most it held)."""
    held = collections.deque()
    state = {"bytes": 0, "most": 0, "end": False, "gone": False, "error": None}
    change = threading.Condition()

    def fill():
        try:
            while True:
                with change:
                    while state["bytes"] >= limit and not state["gone"]:
                        change.wait()
                    if state["gone"]:
                        return
                piece = os.read(source, CHUNK)
                with change:
                    if not piece:
                        return
                    held.append(piece)
                    state["bytes"] += len(piece)
                    state["most"] = max(state["most"], state["bytes"])
                    change.notify_all()
        except OSError as exc:
            state["error"] = exc
        finally:
            with change:
                state["end"] = True
                change.notify_all()

    reader = threading.Thread(target=fill, daemon=True)
    reader.start()
    total = 0
    try:
        while True:
            with change:
                while not held and not state["end"]:
                    change.wait()
                if not held:
                    break
                piece = held.popleft()
            view = memoryview(piece)
            while view:
                view = view[os.write(target, view):]
            total += len(piece)
            with change:
                state["bytes"] -= len(piece)
                change.notify_all()
    finally:
        with change:
            state["gone"] = True
            change.notify_all()
    if state["error"] is not None:
        raise state["error"]
    return total, state["most"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", type=size_of, default=size_of("4G"), help="the most it holds [4G]")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    widen(0)
    widen(1)
    try:
        total, most = pump(0, 1, args.size)
    except BrokenPipeError:
        sys.stderr.write("pipe_buffer: the program after it has ended before the data did\n")
        os._exit(1)
    except OSError as exc:
        sys.stderr.write(f"pipe_buffer: {exc}\n")
        os._exit(1)
    sys.stderr.write(f"pipe_buffer: {total} bytes, {most} held at most\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
