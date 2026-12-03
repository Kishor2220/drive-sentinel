"""Sensor-independent pedal event gate; current web controls remain simulated."""
from __future__ import annotations
import time

class PedalAdapter:
    def __init__(self, emit, debounce_ms=80, clock=None):
        self.emit, self.debounce_ns, self.clock = emit, int(debounce_ms)*1_000_000, clock or time.monotonic_ns
        self.states = {"brake":False,"clutch":False}; self.last = {"brake":0,"clutch":0}
    def submit(self, pedal, pressed, source="simulated"):
        if pedal not in self.states or type(pressed) is not bool: raise ValueError("Invalid pedal event.")
        now = self.clock()
        if pressed == self.states[pedal] or now-self.last[pedal] < self.debounce_ns: return False
        self.states[pedal], self.last[pedal] = pressed, now
        self.emit(pedal, pressed, source, now)
        return True
