"""Drawing and camera helper utilities."""

from __future__ import annotations

import platform
from typing import Iterable, Optional, Tuple

import cv2

import config


def open_camera(camera_index: int, width: int | None = None, height: int | None = None):
    """Open a webcam with a Windows-friendly backend fallback."""
    backends = [cv2.CAP_ANY]
    if platform.system() == "Windows":
        backends.insert(0, cv2.CAP_DSHOW)

    for backend in backends:
        capture = cv2.VideoCapture(camera_index, backend)
        if capture.isOpened():
            if width:
                capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            if height:
                capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            return capture
        capture.release()

    return None


def put_text_with_background(
    frame,
    text: str,
    origin: Tuple[int, int],
    font_scale: float = 0.65,
    text_color: Tuple[int, int, int] = (255, 255, 255),
    bg_color: Tuple[int, int, int] = (32, 32, 32),
    thickness: int = 1,
) -> None:
    """Draw readable text with a solid background rectangle."""
    font = cv2.FONT_HERSHEY_SIMPLEX
    x, y = origin
    (text_width, text_height), baseline = cv2.getTextSize(
        text,
        font,
        font_scale,
        thickness,
    )
    padding = 6
    cv2.rectangle(
        frame,
        (x - padding, y - text_height - padding),
        (x + text_width + padding, y + baseline + padding),
        bg_color,
        cv2.FILLED,
    )
    cv2.putText(
        frame,
        text,
        (x, y),
        font,
        font_scale,
        text_color,
        thickness,
        cv2.LINE_AA,
    )


def format_finger_states(fingers: dict[str, bool]) -> str:
    """Return compact finger states for HUD display."""
    labels = (
        ("T", "thumb"),
        ("I", "index"),
        ("M", "middle"),
        ("R", "ring"),
        ("P", "pinky"),
    )
    return " ".join(f"{short}:{'O' if fingers.get(name, False) else '-'}" for short, name in labels)


def bounding_box(points: Iterable[Tuple[int, int]]) -> Tuple[int, int, int, int]:
    """Return x1, y1, x2, y2 from pixel landmarks."""
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return min(xs), min(ys), max(xs), max(ys)


def select_primary_detection(detections):
    """Return the largest visible hand, used as the control hand."""
    if not detections:
        return None

    def area(detection) -> int:
        x1, y1, x2, y2 = bounding_box(detection.pixel_landmarks)
        return max(x2 - x1, 0) * max(y2 - y1, 0)

    return max(detections, key=area)


def select_detection_by_handedness(detections, handedness: str):
    """Return the largest detected hand matching MediaPipe handedness."""
    matches = [
        detection
        for detection in detections
        if detection.handedness.lower() == handedness.lower()
    ]
    return select_primary_detection(matches)


def draw_mode_status(
    frame,
    operation_mode_enabled: bool,
    control_execution_enabled: bool = True,
) -> None:
    """Draw large operation mode state in the upper-right corner."""
    if not control_execution_enabled:
        text = "DETECT ONLY"
        bg_color = (96, 96, 32)
    else:
        text = "CONTROL ON" if operation_mode_enabled else "CONTROL OFF"
        bg_color = (32, 128, 48) if operation_mode_enabled else (32, 32, 160)
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 1.0
    thickness = 2
    padding = 10
    _, width = frame.shape[:2]
    (text_width, text_height), baseline = cv2.getTextSize(
        text,
        font,
        font_scale,
        thickness,
    )
    x = max(width - text_width - padding * 2 - 12, 12)
    y = 18 + text_height
    cv2.rectangle(
        frame,
        (x - padding, y - text_height - padding),
        (x + text_width + padding, y + baseline + padding),
        bg_color,
        cv2.FILLED,
    )
    cv2.putText(
        frame,
        text,
        (x, y),
        font,
        font_scale,
        (255, 255, 255),
        thickness,
        cv2.LINE_AA,
    )


def draw_hud(
    frame,
    fps: float,
    detections,
    operation_mode_enabled: bool,
    mode_status=None,
    active_action: Optional[str] = None,
    last_action: Optional[str] = None,
    last_action_age: Optional[float] = None,
    debug: bool = False,
    control_execution_enabled: bool = True,
    debug_info: Optional[dict] = None,
) -> None:
    """Draw FPS and current hand recognition state."""
    put_text_with_background(frame, f"FPS: {fps:5.1f}", (12, 28), font_scale=0.7)
    draw_mode_status(frame, operation_mode_enabled, control_execution_enabled)

    y = 62
    if mode_status and mode_status.hold_gesture:
        if mode_status.hold_gesture == config.MODE_ON_GESTURE and not operation_mode_enabled:
            label = f"Hold {config.MODE_ON_GESTURE} to enable"
        elif mode_status.hold_gesture == config.MODE_OFF_GESTURE and operation_mode_enabled:
            label = f"Hold {config.MODE_OFF_GESTURE} to disable"
        else:
            label = f"Holding {mode_status.hold_gesture}"

        if mode_status.required_seconds > 0:
            progress = min(mode_status.hold_seconds / mode_status.required_seconds, 1.0)
            put_text_with_background(
                frame,
                f"{label}: {progress * 100:3.0f}%",
                (12, y),
                font_scale=0.55,
                bg_color=(48, 48, 48),
            )
            y += 30

    if active_action:
        put_text_with_background(
            frame,
            f"Action candidate: {active_action}",
            (12, y),
            font_scale=0.55,
            bg_color=(48, 64, 24),
        )
        y += 30

    if last_action and last_action_age is not None and last_action_age < 2.0:
        put_text_with_background(
            frame,
            f"Executed: {last_action}",
            (12, y),
            font_scale=0.55,
            bg_color=(40, 88, 40),
        )
        y += 30

    if debug and debug_info:
        debug_lines = [
            f"Cursor hand: {debug_info.get('cursor_hand') or '-'} "
            f"{debug_info.get('cursor_gesture') or '-'}",
            f"Action hand: {debug_info.get('action_hand') or '-'} "
            f"{debug_info.get('raw_gesture') or '-'}",
            f"Action stable: {debug_info.get('stable_gesture') or '-'} "
            f"({debug_info.get('stable_hold_seconds', 0.0):.2f}s)",
            f"Action frames: {debug_info.get('candidate_frames', 0)}",
            f"Cooldown: {debug_info.get('cooldown_remaining', 0.0):.2f}s",
            f"Index: {debug_info.get('index_point') or '-'}",
            f"Click ready: {'YES' if debug_info.get('click_available') else 'NO'}",
            f"Control: {'ENABLED' if debug_info.get('control_available') else 'DISABLED'}",
        ]
        for line in debug_lines:
            put_text_with_background(
                frame,
                line,
                (12, y),
                font_scale=0.52,
                bg_color=(64, 48, 24),
            )
            y += 26

    if not detections:
        put_text_with_background(frame, "No hand detected", (12, y), font_scale=0.6)
        return

    for index, detection in enumerate(detections, start=1):
        handedness = f"{detection.handedness} {detection.handedness_score:.2f}"
        put_text_with_background(
            frame,
            f"Hand {index}: {handedness} | {detection.gesture}",
            (12, y),
            font_scale=0.6,
            bg_color=(24, 48, 64),
        )
        y += 30
        put_text_with_background(
            frame,
            f"Fingers: {format_finger_states(detection.fingers)}",
            (12, y),
            font_scale=0.55,
            bg_color=(24, 48, 64),
        )
        y += 36

        x1, y1, x2, y2 = bounding_box(detection.pixel_landmarks)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 210, 255), 2)
        put_text_with_background(
            frame,
            detection.gesture,
            (max(x1, 8), max(y1 - 8, 24)),
            font_scale=0.6,
            bg_color=(0, 96, 128),
        )


def draw_pointer_target(frame, point: Tuple[int, int]) -> None:
    """Draw the current pointer-control target in the camera image."""
    cv2.circle(frame, point, 10, (0, 255, 255), 2)
    cv2.circle(frame, point, 3, (0, 255, 255), cv2.FILLED)
