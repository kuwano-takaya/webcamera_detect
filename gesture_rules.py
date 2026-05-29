"""Gesture classification rules based on MediaPipe hand landmarks.

The rules here are intentionally simple and independent from OpenCV so they
can be tuned later without touching the camera loop.
"""

from __future__ import annotations

from typing import Dict, Iterable, Tuple

import numpy as np


FINGER_NAMES: Tuple[str, ...] = ("thumb", "index", "middle", "ring", "pinky")

WRIST = 0
THUMB_CMC = 1
THUMB_MCP = 2
THUMB_IP = 3
THUMB_TIP = 4
INDEX_MCP = 5
INDEX_PIP = 6
INDEX_DIP = 7
INDEX_TIP = 8
MIDDLE_MCP = 9
MIDDLE_PIP = 10
MIDDLE_DIP = 11
MIDDLE_TIP = 12
RING_MCP = 13
RING_PIP = 14
RING_DIP = 15
RING_TIP = 16
PINKY_MCP = 17
PINKY_PIP = 18
PINKY_DIP = 19
PINKY_TIP = 20

FINGER_JOINTS = {
    "index": (INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP),
    "middle": (MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP),
    "ring": (RING_MCP, RING_PIP, RING_DIP, RING_TIP),
    "pinky": (PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP),
}


def landmarks_to_array(landmarks: Iterable[object]) -> np.ndarray:
    """Convert MediaPipe landmarks into a NumPy array of shape (21, 3)."""
    return np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=np.float32)


def distance_2d(a: np.ndarray, b: np.ndarray) -> float:
    """Return the 2D Euclidean distance between two normalized landmarks."""
    return float(np.linalg.norm(a[:2] - b[:2]))


def joint_angle_degrees(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Return the angle ABC in degrees."""
    ba = a[:2] - b[:2]
    bc = c[:2] - b[:2]
    denom = np.linalg.norm(ba) * np.linalg.norm(bc)
    if denom < 1e-6:
        return 0.0
    cosine = float(np.dot(ba, bc) / denom)
    cosine = float(np.clip(cosine, -1.0, 1.0))
    return float(np.degrees(np.arccos(cosine)))


def hand_scale(points: np.ndarray) -> float:
    """Return a scale value that adapts thresholds to hand size in the frame."""
    wrist_to_middle_mcp = distance_2d(points[WRIST], points[MIDDLE_MCP])
    palm_width = distance_2d(points[INDEX_MCP], points[PINKY_MCP])
    return max(wrist_to_middle_mcp, palm_width, 1e-6)


def is_straight_finger(points: np.ndarray, finger_name: str) -> bool:
    """Return True when a non-thumb finger appears extended."""
    mcp, pip, dip, tip = FINGER_JOINTS[finger_name]
    pip_angle = joint_angle_degrees(points[mcp], points[pip], points[dip])
    dip_angle = joint_angle_degrees(points[pip], points[dip], points[tip])
    tip_from_mcp = distance_2d(points[tip], points[mcp])
    pip_from_mcp = distance_2d(points[pip], points[mcp])
    tip_from_wrist = distance_2d(points[tip], points[WRIST])
    pip_from_wrist = distance_2d(points[pip], points[WRIST])

    return (
        pip_angle > 145.0
        and dip_angle > 135.0
        and tip_from_mcp > pip_from_mcp * 1.18
        and tip_from_wrist > pip_from_wrist * 1.02
    )


def is_thumb_open(points: np.ndarray) -> bool:
    """Return True when the thumb appears separated and mostly straight."""
    mcp_angle = joint_angle_degrees(points[THUMB_CMC], points[THUMB_MCP], points[THUMB_IP])
    ip_angle = joint_angle_degrees(points[THUMB_MCP], points[THUMB_IP], points[THUMB_TIP])
    thumb_span = distance_2d(points[THUMB_TIP], points[INDEX_MCP])
    thumb_ip_span = distance_2d(points[THUMB_IP], points[INDEX_MCP])
    scale = hand_scale(points)

    return (
        mcp_angle > 125.0
        and ip_angle > 135.0
        and thumb_span > thumb_ip_span * 1.08
        and thumb_span > scale * 0.45
    )


def get_finger_states(points: np.ndarray) -> Dict[str, bool]:
    """Return open/closed states for thumb, index, middle, ring, and pinky."""
    states = {
        "thumb": is_thumb_open(points),
        "index": is_straight_finger(points, "index"),
        "middle": is_straight_finger(points, "middle"),
        "ring": is_straight_finger(points, "ring"),
        "pinky": is_straight_finger(points, "pinky"),
    }
    return states


def is_open_palm(fingers: Dict[str, bool]) -> bool:
    """open_palm: all five fingers are open."""
    return all(fingers.get(name, False) for name in FINGER_NAMES)


def is_fist(fingers: Dict[str, bool]) -> bool:
    """fist: all non-thumb fingers are closed."""
    return (
        not fingers.get("index", False)
        and not fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_pointing(fingers: Dict[str, bool]) -> bool:
    """pointing: only the index finger is extended among non-thumb fingers."""
    return (
        fingers.get("index", False)
        and not fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_peace(fingers: Dict[str, bool]) -> bool:
    """peace: index and middle fingers are extended, ring and pinky are closed."""
    return (
        fingers.get("index", False)
        and fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_thumbs_up(points: np.ndarray, fingers: Dict[str, bool]) -> bool:
    """thumbs_up: thumb points upward while the other fingers are closed."""
    scale = hand_scale(points)
    thumb_vector = points[THUMB_TIP][:2] - points[THUMB_MCP][:2]
    thumb_points_up = (
        thumb_vector[1] < -scale * 0.35
        and abs(float(thumb_vector[1])) > abs(float(thumb_vector[0])) * 0.8
    )

    return (
        fingers.get("thumb", False)
        and thumb_points_up
        and not fingers.get("index", False)
        and not fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_pinch(points: np.ndarray) -> bool:
    """pinch: thumb tip and index tip are close."""
    scale = hand_scale(points)
    tip_distance = distance_2d(points[THUMB_TIP], points[INDEX_TIP])
    index_tip_from_mcp = distance_2d(points[INDEX_TIP], points[INDEX_MCP])
    index_pip_from_mcp = distance_2d(points[INDEX_PIP], points[INDEX_MCP])
    thumb_tip_from_mcp = distance_2d(points[THUMB_TIP], points[THUMB_MCP])
    thumb_ip_from_mcp = distance_2d(points[THUMB_IP], points[THUMB_MCP])

    return (
        tip_distance < scale * 0.45
        and index_tip_from_mcp > index_pip_from_mcp * 0.55
        and thumb_tip_from_mcp > thumb_ip_from_mcp * 0.65
    )


def classify_gesture(points: np.ndarray, fingers: Dict[str, bool]) -> str:
    """Return the best gesture tag for the current hand pose."""
    if is_pinch(points):
        return "pinch"
    if is_thumbs_up(points, fingers):
        return "thumbs_up"
    if is_open_palm(fingers):
        return "open_palm"
    if is_peace(fingers):
        return "peace"
    if is_pointing(fingers):
        return "pointing"
    if is_fist(fingers):
        return "fist"
    return "unknown"
