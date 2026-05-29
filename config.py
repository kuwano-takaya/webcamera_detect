"""Runtime configuration loaded from config.yaml with safe defaults."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Dict

try:
    import yaml
except ImportError:  # pragma: no cover - handled at runtime with a clear message.
    yaml = None


DEFAULT_CONFIG: Dict[str, Any] = {
    "camera": {
        "index": 0,
        "width": 1280,
        "height": 720,
        "max_hands": 2,
        "mirror": True,
    },
    "mode": {
        "on_gesture": "open_palm",
        "off_gesture": "fist",
        "on_hold_seconds": 1.2,
        "off_hold_seconds": 0.7,
    },
    "hands": {
        "cursor_hand": "Left",
        "action_hand": "Right",
    },
    "safety": {
        "gesture_stable_frames": 3,
        "gesture_hold_seconds": 0.12,
        "pinch_min_hold_seconds": 0.12,
        "action_cooldown_seconds": 0.8,
        "swipe_cooldown_seconds": 1.0,
    },
    "mouse": {
        "sensitivity": 1.0,
        "smoothing_alpha": 0.28,
        "screen_edge_margin_px": 32,
        "move_duration_seconds": 0.02,
    },
    "swipe": {
        "history_seconds": 0.45,
        "min_distance": 0.16,
        "min_speed": 0.75,
    },
    "actions": {
        "pointing": "mouse_move",
        "pinch": "mouse_left_click",
        "peace": "hotkey:alt+tab",
        "thumbs_up": "key:enter",
        "swipe_right": "key:right",
        "swipe_left": "key:left",
        "open_palm": "key:space",
    },
    "logging": {
        "path": "logs/gesture_log.csv",
    },
}


CONFIG: Dict[str, Any] = deepcopy(DEFAULT_CONFIG)

MODE_ON_GESTURE = "open_palm"
MODE_OFF_GESTURE = "fist"
MODE_ON_HOLD_SECONDS = 1.2
MODE_OFF_HOLD_SECONDS = 0.7
CURSOR_HAND = "Left"
ACTION_HAND = "Right"

ACTION_COOLDOWN_SECONDS = 0.8
SWIPE_COOLDOWN_SECONDS = 1.0
GESTURE_STABLE_FRAMES = 3
GESTURE_HOLD_SECONDS = 0.12
PINCH_MIN_HOLD_SECONDS = 0.12

SWIPE_HISTORY_SECONDS = 0.45
SWIPE_MIN_DISTANCE = 0.16
SWIPE_MIN_SPEED = 0.75

SCREEN_EDGE_MARGIN_PX = 32
MOUSE_SENSITIVITY = 1.0
MOUSE_SMOOTHING_ALPHA = 0.28
MOUSE_MOVE_DURATION_SECONDS = 0.02

DEFAULT_CAMERA_INDEX = 0
DEFAULT_CAMERA_WIDTH = 1280
DEFAULT_CAMERA_HEIGHT = 720
DEFAULT_MAX_HANDS = 2
DEFAULT_MIRROR = True

ACTION_MAP: Dict[str, str] = {}
LOG_PATH = "logs/gesture_log.csv"


def load_config(config_path: str | Path = "config.yaml") -> Dict[str, Any]:
    """Load YAML config and apply it to module globals."""
    path = Path(config_path)
    loaded = deepcopy(DEFAULT_CONFIG)
    if path.exists():
        user_config = _load_yaml_mapping(path)
        if not isinstance(user_config, dict):
            raise ValueError(f"{path} はYAMLのマッピング形式で書いてください。")
        _deep_update(loaded, user_config)

    apply_config(loaded)
    return loaded


def apply_config(settings: Dict[str, Any]) -> None:
    """Apply a config dictionary to compatibility constants."""
    global CONFIG
    global MODE_ON_GESTURE, MODE_OFF_GESTURE, MODE_ON_HOLD_SECONDS, MODE_OFF_HOLD_SECONDS
    global CURSOR_HAND, ACTION_HAND
    global ACTION_COOLDOWN_SECONDS, SWIPE_COOLDOWN_SECONDS
    global GESTURE_STABLE_FRAMES, GESTURE_HOLD_SECONDS, PINCH_MIN_HOLD_SECONDS
    global SWIPE_HISTORY_SECONDS, SWIPE_MIN_DISTANCE, SWIPE_MIN_SPEED
    global SCREEN_EDGE_MARGIN_PX, MOUSE_SENSITIVITY, MOUSE_SMOOTHING_ALPHA
    global MOUSE_MOVE_DURATION_SECONDS
    global DEFAULT_CAMERA_INDEX, DEFAULT_CAMERA_WIDTH, DEFAULT_CAMERA_HEIGHT
    global DEFAULT_MAX_HANDS, DEFAULT_MIRROR, ACTION_MAP, LOG_PATH

    CONFIG = settings
    camera = settings["camera"]
    mode = settings["mode"]
    hands = settings["hands"]
    safety = settings["safety"]
    mouse = settings["mouse"]
    swipe = settings["swipe"]

    DEFAULT_CAMERA_INDEX = int(camera["index"])
    DEFAULT_CAMERA_WIDTH = int(camera["width"])
    DEFAULT_CAMERA_HEIGHT = int(camera["height"])
    DEFAULT_MAX_HANDS = int(camera["max_hands"])
    DEFAULT_MIRROR = bool(camera["mirror"])

    MODE_ON_GESTURE = str(mode["on_gesture"])
    MODE_OFF_GESTURE = str(mode["off_gesture"])
    MODE_ON_HOLD_SECONDS = float(mode["on_hold_seconds"])
    MODE_OFF_HOLD_SECONDS = float(mode["off_hold_seconds"])
    CURSOR_HAND = _normalize_handedness(str(hands["cursor_hand"]))
    ACTION_HAND = _normalize_handedness(str(hands["action_hand"]))

    GESTURE_STABLE_FRAMES = max(1, int(safety["gesture_stable_frames"]))
    GESTURE_HOLD_SECONDS = max(0.0, float(safety["gesture_hold_seconds"]))
    PINCH_MIN_HOLD_SECONDS = max(0.0, float(safety["pinch_min_hold_seconds"]))
    ACTION_COOLDOWN_SECONDS = max(0.0, float(safety["action_cooldown_seconds"]))
    SWIPE_COOLDOWN_SECONDS = max(0.0, float(safety["swipe_cooldown_seconds"]))

    MOUSE_SENSITIVITY = max(0.1, float(mouse["sensitivity"]))
    MOUSE_SMOOTHING_ALPHA = _clamp(float(mouse["smoothing_alpha"]), 0.01, 1.0)
    SCREEN_EDGE_MARGIN_PX = max(0, int(mouse["screen_edge_margin_px"]))
    MOUSE_MOVE_DURATION_SECONDS = max(0.0, float(mouse["move_duration_seconds"]))

    SWIPE_HISTORY_SECONDS = max(0.05, float(swipe["history_seconds"]))
    SWIPE_MIN_DISTANCE = max(0.01, float(swipe["min_distance"]))
    SWIPE_MIN_SPEED = max(0.01, float(swipe["min_speed"]))

    ACTION_MAP = {str(key): str(value) for key, value in settings["actions"].items()}
    LOG_PATH = str(settings["logging"]["path"])


def _deep_update(base: Dict[str, Any], overrides: Dict[str, Any]) -> None:
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value


def _load_yaml_mapping(path: Path) -> Dict[str, Any]:
    if yaml is not None:
        with path.open("r", encoding="utf-8") as file:
            return yaml.safe_load(file) or {}
    return _load_simple_yaml_mapping(path)


def _load_simple_yaml_mapping(path: Path) -> Dict[str, Any]:
    """Load the small nested mapping format used by the bundled config.yaml."""
    root: Dict[str, Any] = {}
    stack: list[tuple[int, Dict[str, Any]]] = [(-1, root)]
    with path.open("r", encoding="utf-8") as file:
        for raw_line in file:
            if not raw_line.strip() or raw_line.lstrip().startswith("#"):
                continue
            indent = len(raw_line) - len(raw_line.lstrip(" "))
            line = raw_line.strip()
            if ":" not in line:
                continue

            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            while stack and indent <= stack[-1][0]:
                stack.pop()
            parent = stack[-1][1]
            if value == "":
                child: Dict[str, Any] = {}
                parent[key] = child
                stack.append((indent, child))
            else:
                parent[key] = _parse_scalar(value)
    return root


def _parse_scalar(value: str) -> Any:
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value.strip("\"'")


def _normalize_handedness(value: str) -> str:
    lowered = value.strip().lower()
    if lowered in {"left", "l"}:
        return "Left"
    if lowered in {"right", "r"}:
        return "Right"
    return value.strip()


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


apply_config(CONFIG)
