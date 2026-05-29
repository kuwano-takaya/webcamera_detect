"""MediaPipe hand detector wrapper."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

import cv2
import mediapipe as mp
import numpy as np

from gesture_rules import classify_gesture, get_finger_states, landmarks_to_array


@dataclass
class HandGestureResult:
    """A single detected hand with gesture metadata."""

    handedness: str
    handedness_score: float
    landmarks: Any
    normalized_landmarks: np.ndarray
    pixel_landmarks: List[Tuple[int, int]]
    fingers: Dict[str, bool]
    gesture: str


class GestureDetector:
    """Detect hands and classify simple gestures from a BGR frame."""

    def __init__(
        self,
        max_num_hands: int = 2,
        model_complexity: int = 1,
        min_detection_confidence: float = 0.6,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        self._mp_hands = mp.solutions.hands
        self._mp_drawing = mp.solutions.drawing_utils
        self._mp_styles = mp.solutions.drawing_styles
        self._hands = self._mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=max_num_hands,
            model_complexity=model_complexity,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def process_frame(self, frame_bgr) -> List[HandGestureResult]:
        """Process one BGR frame and return detected hand results."""
        image_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image_rgb.flags.writeable = False
        results = self._hands.process(image_rgb)

        detections: List[HandGestureResult] = []
        if not results.multi_hand_landmarks or not results.multi_handedness:
            return detections

        height, width = frame_bgr.shape[:2]
        for hand_landmarks, handedness in zip(
            results.multi_hand_landmarks,
            results.multi_handedness,
        ):
            classification = handedness.classification[0]
            label = classification.label
            score = float(classification.score)
            points = landmarks_to_array(hand_landmarks.landmark)
            fingers = get_finger_states(points)
            gesture = classify_gesture(points, fingers)
            pixel_landmarks = [
                (int(lm.x * width), int(lm.y * height)) for lm in hand_landmarks.landmark
            ]

            detections.append(
                HandGestureResult(
                    handedness=label,
                    handedness_score=score,
                    landmarks=hand_landmarks,
                    normalized_landmarks=points,
                    pixel_landmarks=pixel_landmarks,
                    fingers=fingers,
                    gesture=gesture,
                )
            )

        return detections

    def draw_landmarks(self, frame_bgr, detections: List[HandGestureResult]) -> None:
        """Draw MediaPipe hand landmarks and connections on the frame."""
        for detection in detections:
            self._mp_drawing.draw_landmarks(
                frame_bgr,
                detection.landmarks,
                self._mp_hands.HAND_CONNECTIONS,
                self._mp_styles.get_default_hand_landmarks_style(),
                self._mp_styles.get_default_hand_connections_style(),
            )

    def close(self) -> None:
        """Release MediaPipe resources."""
        self._hands.close()
