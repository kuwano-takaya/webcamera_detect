"""PyAutoGUI-based local PC control.

This module contains all PyAutoGUI calls. The main loop is responsible for
calling it only when operation mode is enabled.
"""

from __future__ import annotations

from typing import Optional, Tuple

import pyautogui

import config


pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.02

PyAutoGUIFailSafeException = pyautogui.FailSafeException


class PCController:
    """Execute local mouse and keyboard actions through PyAutoGUI."""

    def __init__(self) -> None:
        self.screen_width, self.screen_height = pyautogui.size()
        self._smoothed_position: Optional[Tuple[float, float]] = None

    def reset_pointer_smoothing(self) -> None:
        """Drop the previous smoothed mouse target."""
        self._smoothed_position = None

    def move_pointer_to_camera_point(
        self,
        camera_point: Tuple[int, int],
        frame_shape: Tuple[int, int, int],
    ) -> None:
        """Move the mouse to the corresponding smoothed screen position."""
        target_x, target_y = self._camera_point_to_screen(camera_point, frame_shape)
        if self._smoothed_position is None:
            smooth_x, smooth_y = target_x, target_y
        else:
            prev_x, prev_y = self._smoothed_position
            alpha = config.MOUSE_SMOOTHING_ALPHA
            smooth_x = prev_x + (target_x - prev_x) * alpha
            smooth_y = prev_y + (target_y - prev_y) * alpha

        self._smoothed_position = (smooth_x, smooth_y)
        pyautogui.moveTo(
            int(round(smooth_x)),
            int(round(smooth_y)),
            duration=config.MOUSE_MOVE_DURATION_SECONDS,
        )

    def execute_action(self, gesture: str) -> str:
        """Execute the configured action for a gesture and return its spec."""
        action_spec = config.ACTION_MAP.get(gesture, "")
        if action_spec == "mouse_left_click":
            pyautogui.click(button="left")
        elif action_spec.startswith("key:"):
            pyautogui.press(action_spec.split(":", 1)[1])
        elif action_spec.startswith("hotkey:"):
            keys = [
                key.strip()
                for key in action_spec.split(":", 1)[1].replace(",", "+").split("+")
                if key.strip()
            ]
            if keys:
                pyautogui.hotkey(*keys)
        return action_spec

    def _camera_point_to_screen(
        self,
        camera_point: Tuple[int, int],
        frame_shape: Tuple[int, int, int],
    ) -> Tuple[float, float]:
        frame_height, frame_width = frame_shape[:2]
        x, y = camera_point
        normalized_x = _clamp(x / max(frame_width, 1), 0.0, 1.0)
        normalized_y = _clamp(y / max(frame_height, 1), 0.0, 1.0)
        sensitivity = config.MOUSE_SENSITIVITY
        normalized_x = _clamp(0.5 + (normalized_x - 0.5) * sensitivity, 0.0, 1.0)
        normalized_y = _clamp(0.5 + (normalized_y - 0.5) * sensitivity, 0.0, 1.0)

        margin = config.SCREEN_EDGE_MARGIN_PX
        usable_width = max(self.screen_width - margin * 2, 1)
        usable_height = max(self.screen_height - margin * 2, 1)
        screen_x = margin + normalized_x * usable_width
        screen_y = margin + normalized_y * usable_height
        return screen_x, screen_y


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))
