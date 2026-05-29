"""State machines for operation mode, cooldowns, and swipe detection."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, Optional, Tuple

import config


INDEX_TIP = 8


@dataclass
class ModeStatus:
    """Current operation mode state and hold progress for display."""

    enabled: bool
    changed: bool
    hold_gesture: Optional[str]
    hold_seconds: float
    required_seconds: float
    stable_gesture: Optional[str]
    stable_hold_seconds: float


class GestureStateManager:
    """Track gesture hold state without performing any PC operation."""

    def __init__(self) -> None:
        self.operation_mode_enabled = False
        self.raw_gesture: Optional[str] = None
        self.candidate_gesture: Optional[str] = None
        self.candidate_frames = 0
        self.candidate_start: Optional[float] = None
        self.stable_gesture: Optional[str] = None
        self.stable_gesture_start: Optional[float] = None

        self._mode_hold_gesture: Optional[str] = None
        self._mode_hold_start: Optional[float] = None

        self._action_gesture: Optional[str] = None
        self._action_gesture_start: Optional[float] = None
        self._suppressed_action_gesture: Optional[str] = None
        self._last_action_times: Dict[str, float] = {}

        self._x_history: Deque[Tuple[float, float]] = deque()
        self._last_swipe_time = 0.0
        self.last_action: Optional[str] = None
        self.last_action_time = 0.0

    def update_observation(self, gesture: Optional[str], now: float) -> Optional[str]:
        """Return a gesture only after frame-count and hold-time stabilization."""
        self.raw_gesture = gesture
        if gesture != self.candidate_gesture:
            self.candidate_gesture = gesture
            self.candidate_frames = 1 if gesture else 0
            self.candidate_start = now if gesture else None
        elif gesture:
            self.candidate_frames += 1

        candidate_hold = self.candidate_hold_seconds(now)
        if (
            gesture
            and self.candidate_frames >= config.GESTURE_STABLE_FRAMES
            and candidate_hold >= config.GESTURE_HOLD_SECONDS
        ):
            if gesture != self.stable_gesture:
                self.stable_gesture = gesture
                self.stable_gesture_start = self.candidate_start
        elif gesture != self.stable_gesture:
            self.stable_gesture = None
            self.stable_gesture_start = None

        return self.stable_gesture

    def update_mode(self, gesture: Optional[str], now: float) -> ModeStatus:
        """Update operation mode from held open_palm/fist gestures."""
        mode_gestures = {config.MODE_ON_GESTURE, config.MODE_OFF_GESTURE}
        hold_gesture = gesture if gesture in mode_gestures else None
        changed = False

        if hold_gesture != self._mode_hold_gesture:
            self._mode_hold_gesture = hold_gesture
            self._mode_hold_start = now if hold_gesture else None

        hold_seconds = 0.0
        if self._mode_hold_start is not None:
            hold_seconds = now - self._mode_hold_start

        required_seconds = 0.0
        if hold_gesture == config.MODE_ON_GESTURE:
            required_seconds = config.MODE_ON_HOLD_SECONDS
            if not self.operation_mode_enabled and hold_seconds >= required_seconds:
                self.operation_mode_enabled = True
                changed = True
                self._suppressed_action_gesture = config.MODE_ON_GESTURE
                self._last_action_times.clear()
                self.clear_motion_history()
        elif hold_gesture == config.MODE_OFF_GESTURE:
            required_seconds = config.MODE_OFF_HOLD_SECONDS
            if self.operation_mode_enabled and hold_seconds >= required_seconds:
                self.operation_mode_enabled = False
                changed = True
                self._suppressed_action_gesture = None
                self._last_action_times.clear()
                self.clear_motion_history()

        return ModeStatus(
            enabled=self.operation_mode_enabled,
            changed=changed,
            hold_gesture=hold_gesture,
            hold_seconds=hold_seconds,
            required_seconds=required_seconds,
            stable_gesture=self.stable_gesture,
            stable_hold_seconds=self.stable_hold_seconds(now),
        )

    def update_action_gesture(self, gesture: Optional[str], now: float) -> None:
        """Track how long the current action gesture has been stable."""
        if gesture != self._suppressed_action_gesture:
            self._suppressed_action_gesture = None

        if gesture != self._action_gesture:
            self._action_gesture = gesture
            self._action_gesture_start = now if gesture else None

    def should_execute_action(self, action: str, now: float) -> bool:
        """Return True once when an action passes mode, stability, and cooldown checks."""
        if not self.operation_mode_enabled:
            return False
        if action not in _discrete_actions():
            return False
        if action == self._suppressed_action_gesture:
            return False

        if not action.startswith("swipe_"):
            if self._action_gesture != action or self._action_gesture_start is None:
                return False
            if now - self._action_gesture_start < config.GESTURE_HOLD_SECONDS:
                return False
            if action == "pinch" and now - self._action_gesture_start < config.PINCH_MIN_HOLD_SECONDS:
                return False

        cooldown = (
            config.SWIPE_COOLDOWN_SECONDS
            if action.startswith("swipe_")
            else config.ACTION_COOLDOWN_SECONDS
        )
        last_time = self._last_action_times.get(action, -999.0)
        if now - last_time < cooldown:
            return False

        self._last_action_times[action] = now
        self.last_action = action
        self.last_action_time = now
        return True

    def cooldown_remaining(self, action: Optional[str], now: float) -> float:
        """Return remaining cooldown seconds for the given action."""
        if not action or action not in _discrete_actions():
            return 0.0
        cooldown = (
            config.SWIPE_COOLDOWN_SECONDS
            if action.startswith("swipe_")
            else config.ACTION_COOLDOWN_SECONDS
        )
        last_time = self._last_action_times.get(action, -999.0)
        return max(0.0, cooldown - (now - last_time))

    def is_click_available(self, now: float) -> bool:
        """Return whether a pinch click could fire at this moment."""
        if not self.operation_mode_enabled:
            return False
        if self.stable_gesture != "pinch":
            return False
        if self.stable_hold_seconds(now) < config.PINCH_MIN_HOLD_SECONDS:
            return False
        return self.cooldown_remaining("pinch", now) <= 0.0

    def update_swipe(self, points: Any, now: float) -> Optional[str]:
        """Detect a horizontal swipe from index-tip movement."""
        x = float(points[INDEX_TIP][0])
        self._x_history.append((now, x))

        while self._x_history and now - self._x_history[0][0] > config.SWIPE_HISTORY_SECONDS:
            self._x_history.popleft()

        if now - self._last_swipe_time < config.SWIPE_COOLDOWN_SECONDS:
            return None
        if len(self._x_history) < 2:
            return None

        oldest_time, oldest_x = self._x_history[0]
        dt = max(now - oldest_time, 1e-6)
        dx = x - oldest_x
        speed = abs(dx) / dt

        if abs(dx) < config.SWIPE_MIN_DISTANCE:
            return None
        if speed < config.SWIPE_MIN_SPEED:
            return None

        self._last_swipe_time = now
        self._x_history.clear()
        return "swipe_right" if dx > 0 else "swipe_left"

    def clear_motion_history(self) -> None:
        """Clear movement history after mode changes or hand loss."""
        self._x_history.clear()

    def action_age(self, now: float) -> Optional[float]:
        """Return how many seconds ago the last action was executed."""
        if self.last_action is None:
            return None
        return now - self.last_action_time

    def candidate_hold_seconds(self, now: float) -> float:
        """Return how long the current raw candidate has been held."""
        if self.candidate_start is None:
            return 0.0
        return now - self.candidate_start

    def stable_hold_seconds(self, now: float) -> float:
        """Return how long the current stable gesture has been held."""
        if self.stable_gesture_start is None:
            return 0.0
        return now - self.stable_gesture_start


def _discrete_actions() -> set[str]:
    return {
        gesture
        for gesture, action_spec in config.ACTION_MAP.items()
        if action_spec and action_spec != "mouse_move"
    }
