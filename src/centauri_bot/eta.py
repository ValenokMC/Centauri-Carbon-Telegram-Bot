# -*- coding: utf-8 -*-
"""How long the rest of the print will take, honest to what changed mid-job.

The slicer's total says nothing about *this* run once the owner removes a
model or turns the speed up. Orca, though, writes into the G-code everything
needed to do better:

* ``M73 P.. R..`` roughly once per minute of slicer time: the slicer's own
  remaining-time curve along the file, including slow first layers and fast
  infill;
* ``EXCLUDE_OBJECT_START/END NAME=..`` around every object in every layer.

Together they give, for any byte position in the file, how many slicer
seconds are still ahead and whose they are. An excluded model's share is
dropped at once. What is left is scaled by the pace this printer actually
keeps against the slicer, measured since the last speed or object change.
Speed changes rescale the estimate immediately.
"""
import re

M73_RE = re.compile(rb"^M73\b[^;]*?\bR(\d+(?:\.\d+)?)", re.I)
OBJECT_RE = re.compile(rb"^EXCLUDE_OBJECT_(START|END)\b(?:[^;]*?\bNAME=(\S+))?", re.I)

DEFAULT_WEIGHT = 15 * 60
SPEED_CHANGE_WEIGHT = 5 * 60
PACE_LIMITS = (0.25, 4.0)


def object_key(name):
    """Klipper upper-cases object names; the G-code keeps the slicer's case."""
    return str(name or "").strip().upper()


class Profile(object):
    """Slicer seconds along the file, split into pieces owned by objects."""

    def __init__(self, pieces):
        # (start, end, seconds, owner) with owner "" for travel, start G-code...
        self.pieces = pieces
        self.total = sum(piece[2] for piece in pieces)

    def remaining(self, position, excluded=()):
        """Slicer seconds after ``position`` that will still be printed."""
        excluded = set(excluded or ())
        left = 0.0
        for start, end, seconds, owner in self.pieces:
            if end <= position or (owner and owner in excluded):
                continue
            if start >= position:
                left += seconds
            else:
                left += seconds * (end - position) / float(end - start)
        return left


def parse(lines):
    """Build a Profile from an iterable of raw G-code lines (bytes).

    Returns None when the file carries no M73 remaining-time marks: without
    them the estimate would be a guess, and the caller keeps its old one.
    """
    pieces = []
    pending = []          # pieces since the last R drop: [start, end, owner]
    owner = ""
    piece_start = 0
    last_r = None
    offset = 0

    def close(at):
        if at > piece_start:
            pending.append([piece_start, at, owner])

    def spend(seconds):
        size = sum(end - start for start, end, _o in pending)
        for start, end, who in pending:
            share = seconds * (end - start) / float(size) if size else 0.0
            pieces.append((start, end, share, who))
        del pending[:]

    for line in lines:
        begin, offset = offset, offset + len(line)
        head = line.lstrip()[:16].upper()
        if head.startswith(b"M73"):
            match = M73_RE.match(line.lstrip())
            if match:
                r = float(match.group(1)) * 60.0
                # Orca also emits M73 on percentage ticks. Closing here would
                # charge the entire minute to the bytes after the last tick.
                if last_r is not None and r >= last_r:
                    continue
                close(begin)
                # Before the first mark the slicer has not started counting.
                spend(last_r - r if last_r is not None else 0.0)
                last_r = r
                piece_start = begin
        elif head.startswith(b"EXCLUDE_OBJECT_"):
            match = OBJECT_RE.match(line.lstrip())
            if match:
                close(begin)
                piece_start = begin
                if match.group(1).upper() == b"START" and match.group(2):
                    owner = object_key(match.group(2).decode("utf-8", "replace"))
                else:
                    owner = ""
    if last_r is None:
        return None
    close(offset)
    spend(last_r)
    return Profile([piece for piece in pieces if piece[1] > piece[0]])


class Estimator(object):
    """Remaining print time for one job, fed with every status poll."""

    def __init__(self, profile):
        self.profile = profile
        self._reset()

    def _reset(self):
        self.speed = None
        self.excluded = frozenset()
        self.pace = self.prior_pace = 1.0
        self.prior_weight = DEFAULT_WEIGHT
        self.start = (0, 0)
        self.last = (0, 0)

    def update(self, elapsed, position, speed=100, excluded=(), paused=False):
        """Seconds still to print. ``elapsed`` is Klipper's print_duration."""
        excluded = frozenset(object_key(name) for name in (excluded or ()))
        left = self.profile.remaining(position, excluded)
        if paused:
            return int(left * self.pace)

        speed = speed or 100
        if position < self.last[1] or elapsed < self.last[0]:
            self._reset()  # file restarted
        if self.speed is not None and speed != self.speed:
            self.prior_pace = self.pace * self.speed / float(speed)
            self.prior_weight = SPEED_CHANGE_WEIGHT
            self.start = (elapsed, position)
        elif excluded != self.excluded:
            # Earlier elapsed time may include work on now-excluded objects,
            # even when we first connect partway through a print.
            self.prior_pace = self.pace
            self.prior_weight = DEFAULT_WEIGHT
            self.start = (elapsed, position)
        self.speed = speed
        self.excluded = excluded
        self.last = (elapsed, position)

        a0, p0 = self.start
        actual = elapsed - a0
        slicer = self.profile.remaining(p0, excluded) - left
        # A short local slowdown should not dominate hours of remaining work.
        pace = (actual + self.prior_weight * self.prior_pace) / (slicer + self.prior_weight)
        self.pace = max(PACE_LIMITS[0], min(PACE_LIMITS[1], pace))
        return int(left * self.pace)
