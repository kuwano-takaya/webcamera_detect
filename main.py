"""Run real-time webcam hand gesture visualization."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2

import config
from action_logger import GestureEventLogger
from gesture_detector import GestureDetector
from gesture_rules import INDEX_TIP
from state_manager import GestureStateManager
from utils import (
    draw_hud,
    draw_pointer_target,
    open_camera,
    select_detection_by_handedness,
)


WINDOW_NAME = "Gesture PC Control - ESC/q to exit"


class NoFailSafeException(Exception):
    """Placeholder used when PyAutoGUI is disabled."""


def parse_args() -> argparse.Namespace:
    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument(
        "--config",
        default=str(Path(__file__).with_name("config.yaml")),
        help="Path to config.yaml.",
    )
    pre_args, _ = pre_parser.parse_known_args()
    config.load_config(pre_args.config)

    parser = argparse.ArgumentParser(
        description="Real-time local hand gesture visualization with OpenCV and MediaPipe.",
        parents=[pre_parser],
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=config.DEFAULT_CAMERA_INDEX,
        help=f"Webcam index. Default: {config.DEFAULT_CAMERA_INDEX}",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=config.DEFAULT_CAMERA_WIDTH,
        help="Requested camera width.",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=config.DEFAULT_CAMERA_HEIGHT,
        help="Requested camera height.",
    )
    parser.add_argument(
        "--max-hands",
        type=int,
        default=config.DEFAULT_MAX_HANDS,
        help="Maximum number of hands.",
    )
    parser.add_argument(
        "--no-mirror",
        action="store_true",
        help="Disable horizontal mirror display. Handedness labels are most natural with mirroring.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show detailed debug values on the camera window.",
    )
    parser.add_argument(
        "--no-control",
        action="store_true",
        help="Run detection and visualization only. PyAutoGUI is not imported or executed.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    mirror = config.DEFAULT_MIRROR and not args.no_mirror
    control_execution_enabled = not args.no_control

    controller = None
    failsafe_exception = NoFailSafeException
    if control_execution_enabled:
        try:
            from pc_controller import PCController, PyAutoGUIFailSafeException
        except ImportError as import_error:
            print(
                "エラー: PyAutoGUIを読み込めませんでした。"
                " `pip install -r requirements.txt` を実行してください。\n"
                f"詳細: {import_error}",
                file=sys.stderr,
            )
            return 1

        failsafe_exception = PyAutoGUIFailSafeException
        try:
            controller = PCController()
        except Exception as exc:
            print(f"エラー: PyAutoGUIの初期化に失敗しました: {exc}", file=sys.stderr)
            return 1

    capture = open_camera(args.camera, args.width, args.height)
    if capture is None:
        print(
            f"エラー: Webカメラを開けませんでした。camera index={args.camera} "
            "を確認し、他のアプリがカメラを使用していないか確認してください。",
            file=sys.stderr,
        )
        return 1

    detector = GestureDetector(max_num_hands=args.max_hands)
    action_state = GestureStateManager()
    cursor_state = GestureStateManager()
    log_path = Path(config.LOG_PATH)
    if not log_path.is_absolute():
        log_path = Path(__file__).resolve().parent / log_path
    logger = GestureEventLogger(str(log_path))
    fps = 0.0
    previous_time = time.perf_counter()

    try:
        while True:
            ok, frame = capture.read()
            if not ok or frame is None:
                print("エラー: Webカメラからフレームを取得できませんでした。", file=sys.stderr)
                return 1

            if mirror:
                frame = cv2.flip(frame, 1)

            now = time.perf_counter()
            elapsed = max(now - previous_time, 1e-6)
            previous_time = now
            instant_fps = 1.0 / elapsed
            fps = instant_fps if fps == 0.0 else (fps * 0.9 + instant_fps * 0.1)

            detections = detector.process_frame(frame)
            cursor_hand = select_detection_by_handedness(detections, config.CURSOR_HAND)
            action_hand = select_detection_by_handedness(detections, config.ACTION_HAND)

            cursor_raw_gesture = cursor_hand.gesture if cursor_hand else None
            cursor_stable_gesture = cursor_state.update_observation(cursor_raw_gesture, now)

            raw_gesture = action_hand.gesture if action_hand else None
            stable_gesture = action_state.update_observation(raw_gesture, now)
            mode_status = action_state.update_mode(stable_gesture, now)
            action_state.update_action_gesture(stable_gesture, now)

            if mode_status.changed:
                logger.log_event(
                    stable_gesture,
                    "control_mode_on"
                    if action_state.operation_mode_enabled
                    else "control_mode_off",
                    action_hand.handedness_score if action_hand else None,
                    action_state.operation_mode_enabled,
                )

            active_action = stable_gesture
            pointer_target = None
            index_point = None
            if action_hand is None:
                action_state.clear_motion_history()
            if cursor_hand is None:
                if controller:
                    controller.reset_pointer_smoothing()
            else:
                index_point = cursor_hand.pixel_landmarks[INDEX_TIP]

            swipe_action = None
            if action_hand and action_state.operation_mode_enabled:
                swipe_action = action_state.update_swipe(action_hand.normalized_landmarks, now)
            if swipe_action:
                active_action = swipe_action

            if not action_state.operation_mode_enabled:
                if controller:
                    controller.reset_pointer_smoothing()
            else:
                if (
                    control_execution_enabled
                    and controller
                    and cursor_hand
                    and cursor_stable_gesture == "pointing"
                    and config.ACTION_MAP.get("pointing") == "mouse_move"
                ):
                    controller.move_pointer_to_camera_point(index_point, frame.shape)
                    pointer_target = index_point
                else:
                    if controller:
                        controller.reset_pointer_smoothing()

                action_to_execute = swipe_action or stable_gesture
                if (
                    control_execution_enabled
                    and controller
                    and action_state.should_execute_action(action_to_execute, now)
                ):
                    action_spec = controller.execute_action(action_to_execute)
                    logger.log_event(
                        action_to_execute,
                        action_spec,
                        action_hand.handedness_score if action_hand else None,
                        action_state.operation_mode_enabled,
                    )

            detector.draw_landmarks(frame, detections)
            if pointer_target:
                draw_pointer_target(frame, pointer_target)
            cooldown_remaining = action_state.cooldown_remaining(active_action, now)
            draw_hud(
                frame,
                fps,
                detections,
                action_state.operation_mode_enabled,
                mode_status=mode_status,
                active_action=active_action,
                last_action=action_state.last_action,
                last_action_age=action_state.action_age(now),
                debug=args.debug,
                control_execution_enabled=control_execution_enabled,
                debug_info={
                    "cursor_hand": cursor_hand.handedness if cursor_hand else None,
                    "cursor_gesture": cursor_stable_gesture,
                    "action_hand": action_hand.handedness if action_hand else None,
                    "raw_gesture": raw_gesture,
                    "stable_gesture": stable_gesture,
                    "stable_hold_seconds": action_state.stable_hold_seconds(now),
                    "candidate_frames": action_state.candidate_frames,
                    "cooldown_remaining": cooldown_remaining,
                    "index_point": index_point,
                    "click_available": action_state.is_click_available(now),
                    "control_available": control_execution_enabled
                    and action_state.operation_mode_enabled,
                },
            )

            cv2.imshow(WINDOW_NAME, frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q"), ord("Q")):
                break
    except failsafe_exception:
        print(
            "安全停止: PyAutoGUI FAILSAFE が作動しました。"
            "マウスカーソルが画面左上に移動したため終了します。",
            file=sys.stderr,
        )
        return 1
    finally:
        detector.close()
        capture.release()
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
