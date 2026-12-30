"""MediaPipe-based detector for externally visible human body parts.

Models are created lazily, once per analyzer instance, and reused across
frames. The detector is CPU-friendly and does not require a GPU.
"""

from __future__ import annotations

import os
from typing import Any

from .geometry import points_bbox, union_boxes
from .models import Region
from .targets import (
    CHIN_INDEX,
    FACE_OVAL_INDICES,
    LEFT_ANKLE,
    LEFT_EAR_INDICES,
    LEFT_ELBOW,
    LEFT_EYE_INDICES,
    LEFT_FOOT_INDEX,
    LEFT_HEEL,
    LEFT_HIP,
    LEFT_KNEE,
    LEFT_SHOULDER,
    LEFT_WRIST,
    MOUTH_INDICES,
    NOSE_INDICES,
    RIGHT_ANKLE,
    RIGHT_EAR_INDICES,
    RIGHT_ELBOW,
    RIGHT_EYE_INDICES,
    RIGHT_FOOT_INDEX,
    RIGHT_HEEL,
    RIGHT_HIP,
    RIGHT_KNEE,
    RIGHT_SHOULDER,
    RIGHT_WRIST,
    targets_need_face,
    targets_need_hands,
    targets_need_pose,
)


class DetectorUnavailableError(RuntimeError):
    """Raised when the MediaPipe runtime cannot be imported or initialized."""


class MediaPipeAnalyzer:
    """Detect body-part regions in BGR frames using MediaPipe Solutions."""

    def __init__(
        self,
        min_detection_confidence: float = 0.5,
        min_visibility: float = 0.3,
        pose_model_complexity: int = 1,
    ) -> None:
        self.min_detection_confidence = float(min_detection_confidence)
        self.min_visibility = float(min_visibility)
        self.pose_model_complexity = int(pose_model_complexity)
        self._mp: Any = None
        self._face_mesh: Any = None
        self._pose: Any = None
        self._hands: Any = None

    def _ensure_import(self) -> Any:
        if self._mp is not None:
            return self._mp
        os.environ.setdefault("GLOG_minloglevel", "3")
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
        try:
            import mediapipe as mp  # type: ignore
        except Exception as exc:  # pragma: no cover - environment specific
            raise DetectorUnavailableError(
                "MediaPipe is not installed. Run: pip install 'mediapipe==0.10.21'"
            ) from exc
        self._mp = mp
        return mp

    def _ensure_face(self) -> Any:
        if self._face_mesh is None:
            mp = self._ensure_import()
            try:
                self._face_mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=True,
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=self.min_detection_confidence,
                )
            except FileNotFoundError as exc:  # pragma: no cover - environment specific
                raise DetectorUnavailableError(
                    "MediaPipe could not open its bundled model files. This usually happens when "
                    "the Python environment is installed under a path containing non-ASCII characters. "
                    "Install the environment under an ASCII-only path (for example C:\\venvs\\crop)."
                ) from exc
        return self._face_mesh

    def _ensure_pose(self) -> Any:
        if self._pose is None:
            mp = self._ensure_import()
            try:
                self._pose = mp.solutions.pose.Pose(
                    static_image_mode=True,
                    model_complexity=self.pose_model_complexity,
                    enable_segmentation=False,
                    min_detection_confidence=self.min_detection_confidence,
                )
            except FileNotFoundError as exc:  # pragma: no cover - environment specific
                raise DetectorUnavailableError(
                    "MediaPipe could not open its bundled model files. Install the Python "
                    "environment under an ASCII-only path."
                ) from exc
        return self._pose

    def _ensure_hands(self) -> Any:
        if self._hands is None:
            mp = self._ensure_import()
            try:
                self._hands = mp.solutions.hands.Hands(
                    static_image_mode=True,
                    max_num_hands=2,
                    model_complexity=1,
                    min_detection_confidence=self.min_detection_confidence,
                )
            except FileNotFoundError as exc:  # pragma: no cover - environment specific
                raise DetectorUnavailableError(
                    "MediaPipe could not open its bundled model files. Install the Python "
                    "environment under an ASCII-only path."
                ) from exc
        return self._hands

    def close(self) -> None:
        for obj in (self._face_mesh, self._pose, self._hands):
            try:
                if obj is not None:
                    obj.close()
            except Exception:
                pass
        self._face_mesh = self._pose = self._hands = None

    def __enter__(self) -> "MediaPipeAnalyzer":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def detect(self, image_bgr: Any, targets: list[str]) -> list[Region]:
        """Return all regions matching *targets* in one BGR frame."""
        h, w = image_bgr.shape[:2]
        if w < 16 or h < 16:
            return []
        rgb = image_bgr[:, :, ::-1]

        face_lms = None
        pose_lms = None
        hand_result = None
        if targets_need_face(targets) or "neck" in targets:
            face_lms = self._detect_face(rgb)
        if targets_need_pose(targets) or ("neck" in targets and face_lms is None):
            pose_lms = self._detect_pose(rgb)
        if targets_need_hands(targets):
            hand_result = self._detect_hands(rgb)

        regions: list[Region] = []
        for target in targets:
            regions.extend(
                self._regions_for_target(target, face_lms, pose_lms, hand_result, w, h)
            )
        return regions

    # ------------------------------------------------------------------
    # Model inference
    # ------------------------------------------------------------------
    def _detect_face(self, rgb: Any) -> Any:
        face_mesh = self._ensure_face()
        result = face_mesh.process(rgb)
        faces = result.multi_face_landmarks
        if not faces:
            return None
        return faces[0].landmark

    def _detect_pose(self, rgb: Any) -> Any:
        pose = self._ensure_pose()
        result = pose.process(rgb)
        if not result.pose_landmarks:
            return None
        return result.pose_landmarks.landmark

    def _detect_hands(self, rgb: Any) -> Any:
        hands = self._ensure_hands()
        result = hands.process(rgb)
        if not result.multi_hand_landmarks:
            return None
        return result

    # ------------------------------------------------------------------
    # Landmark helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _norm_points(landmarks: Any, indices: tuple[int, ...], w: int, h: int) -> list[tuple[float, float]]:
        points: list[tuple[float, float]] = []
        for index in indices:
            if index >= len(landmarks):
                continue
            lm = landmarks[index]
            x = min(1.0, max(0.0, float(lm.x))) * w
            y = min(1.0, max(0.0, float(lm.y))) * h
            points.append((x, y))
        return points

    def _face_region(
        self,
        target: str,
        label: str,
        indices: tuple[int, ...],
        landmarks: Any,
        w: int,
        h: int,
        precision: str = "landmark",
        note: str = "",
    ) -> Region | None:
        pts = self._norm_points(landmarks, indices, w, h)
        if len(pts) < 2:
            return None
        return Region(
            target=target,
            label=label,
            bbox=points_bbox(pts),
            confidence=0.95,
            precision=precision,
            points_used=len(pts),
            note=note,
        )

    def _visible_pose_points(
        self, pose_lms: Any, indices: tuple[int, ...], w: int, h: int
    ) -> tuple[list[tuple[float, float]], float]:
        pts: list[tuple[float, float]] = []
        visibilities: list[float] = []
        for index in indices:
            if index >= len(pose_lms):
                continue
            lm = pose_lms[index]
            visibility = float(getattr(lm, "visibility", 1.0))
            if visibility < self.min_visibility:
                continue
            pts.append((min(1.0, max(0.0, lm.x)) * w, min(1.0, max(0.0, lm.y)) * h))
            visibilities.append(visibility)
        confidence = sum(visibilities) / len(visibilities) if visibilities else 0.0
        return pts, confidence

    def _pose_region(
        self,
        target: str,
        label: str,
        pose_lms: Any,
        indices: tuple[int, ...],
        w: int,
        h: int,
        min_points: int = 2,
        extra_points: list[tuple[float, float]] | None = None,
    ) -> Region | None:
        pts, confidence = self._visible_pose_points(pose_lms, indices, w, h)
        if len(pts) < min_points:
            return None
        if extra_points:
            pts.extend(extra_points)
        return Region(
            target=target,
            label=label,
            bbox=points_bbox(pts),
            confidence=confidence,
            precision="pose",
            points_used=len(pts),
        )

    # ------------------------------------------------------------------
    # Per-target region construction
    # ------------------------------------------------------------------
    def _regions_for_target(
        self,
        target: str,
        face_lms: Any,
        pose_lms: Any,
        hand_result: Any,
        w: int,
        h: int,
    ) -> list[Region]:
        out: list[Region] = []

        if target == "face":
            if face_lms is not None:
                region = self._face_region("face", "face", FACE_OVAL_INDICES, face_lms, w, h)
                if region:
                    out.append(region)
            return out

        if target == "head":
            if face_lms is not None:
                pts = self._norm_points(face_lms, FACE_OVAL_INDICES, w, h)
                pts += self._norm_points(face_lms, LEFT_EAR_INDICES, w, h)
                pts += self._norm_points(face_lms, RIGHT_EAR_INDICES, w, h)
                if len(pts) >= 2:
                    out.append(
                        Region(
                            target="head",
                            label="head",
                            bbox=points_bbox(pts),
                            confidence=0.9,
                            precision="landmark",
                            points_used=len(pts),
                        )
                    )
            elif pose_lms is not None:
                region = self._pose_region("head", "head", pose_lms, (0, 2, 5, 7, 8, 9, 10), w, h, 3)
                if region:
                    out.append(region)
            return out

        if target in {"eyes", "left_eye", "right_eye"}:
            if face_lms is not None:
                mapping = {
                    "left_eye": ("left_eye", LEFT_EYE_INDICES),
                    "right_eye": ("right_eye", RIGHT_EYE_INDICES),
                }
                if target == "eyes":
                    for label, indices in mapping.values():
                        region = self._face_region("eyes", label, indices, face_lms, w, h)
                        if region:
                            out.append(region)
                else:
                    label, indices = mapping[target]
                    region = self._face_region(target, label, indices, face_lms, w, h)
                    if region:
                        out.append(region)
            return out

        if target == "nose":
            if face_lms is not None:
                region = self._face_region("nose", "nose", NOSE_INDICES, face_lms, w, h)
                if region:
                    out.append(region)
            return out

        if target == "mouth":
            if face_lms is not None:
                region = self._face_region("mouth", "mouth", MOUTH_INDICES, face_lms, w, h)
                if region:
                    out.append(region)
            return out

        if target in {"ears", "left_ear", "right_ear"}:
            mapping = {
                "left_ear": LEFT_EAR_INDICES,
                "right_ear": RIGHT_EAR_INDICES,
            }
            if target == "ears":
                for label, indices in mapping.items():
                    if face_lms is not None:
                        region = self._face_region(
                            "ears", label, indices, face_lms, w, h,
                            precision="approx", note="Estimated from face-mesh side contours.",
                        )
                        if region:
                            out.append(region)
            else:
                if face_lms is not None:
                    region = self._face_region(
                        target, target, mapping[target], face_lms, w, h,
                        precision="approx", note="Estimated from face-mesh side contours.",
                    )
                    if region:
                        out.append(region)
                elif pose_lms is not None:
                    index = 7 if target == "left_ear" else 8
                    region = self._pose_region(target, target, pose_lms, (index,), w, h, 1)
                    if region:
                        out.append(region)
            return out

        if target == "neck":
            pts: list[tuple[float, float]] = []
            if face_lms is not None:
                chin = self._norm_points(face_lms, (CHIN_INDEX,), w, h)
                pts.extend(chin)
            if pose_lms is not None:
                shoulder_pts, _ = self._visible_pose_points(pose_lms, (LEFT_SHOULDER, RIGHT_SHOULDER), w, h)
                pts.extend(shoulder_pts)
                if not pts:
                    ear_pts, _ = self._visible_pose_points(pose_lms, (7, 8), w, h)
                    pts.extend(ear_pts)
            if len(pts) >= 2:
                out.append(
                    Region(
                        target="neck",
                        label="neck",
                        bbox=points_bbox(pts),
                        confidence=0.8,
                        precision="landmark",
                        points_used=len(pts),
                    )
                )
            return out

        if target == "shoulders":
            if pose_lms is not None:
                region = self._pose_region("shoulders", "shoulders", pose_lms, (LEFT_SHOULDER, RIGHT_SHOULDER), w, h, 2)
                if region:
                    out.append(region)
            return out

        if target == "torso":
            if pose_lms is not None:
                region = self._pose_region(
                    "torso", "torso", pose_lms,
                    (LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP),
                    w, h, 3,
                )
                if region:
                    out.append(region)
            return out

        if target == "upper_body":
            if pose_lms is not None:
                extra: list[tuple[float, float]] = []
                if face_lms is not None:
                    extra = self._norm_points(face_lms, FACE_OVAL_INDICES, w, h)
                region = self._pose_region(
                    "upper_body", "upper_body", pose_lms,
                    (0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 23, 24),
                    w, h, 3, extra_points=extra,
                )
                if region:
                    out.append(region)
            return out

        if target == "body":
            if pose_lms is not None:
                all_indices = tuple(range(33))
                pts, confidence = self._visible_pose_points(pose_lms, all_indices, w, h)
                # Require a reasonably complete person, not just a face fragment.
                core_visible = any(
                    idx < len(pose_lms) and float(getattr(pose_lms[idx], "visibility", 1.0)) >= self.min_visibility
                    for idx in (LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP)
                )
                if len(pts) >= 6 and core_visible:
                    out.append(
                        Region(
                            target="body",
                            label="body",
                            bbox=points_bbox(pts),
                            confidence=confidence,
                            precision="pose",
                            points_used=len(pts),
                        )
                    )
            return out

        if target in {"hands", "left_hand", "right_hand"}:
            if hand_result is None:
                return out
            for index, hand_landmarks in enumerate(hand_result.multi_hand_landmarks):
                pts = self._norm_points(hand_landmarks.landmark, tuple(range(21)), w, h)
                if len(pts) < 5:
                    continue
                label = "hand"
                confidence = 0.8
                try:
                    classification = hand_result.multi_handedness[index].classification[0]
                    label = "left_hand" if classification.label.lower() == "left" else "right_hand"
                    confidence = float(classification.score)
                except Exception:
                    pass
                if target in {"left_hand", "right_hand"} and label != target:
                    continue
                if confidence < self.min_detection_confidence:
                    continue
                out.append(
                    Region(
                        target=target,
                        label=label,
                        bbox=points_bbox(pts),
                        confidence=confidence,
                        precision="hand",
                        points_used=len(pts),
                    )
                )
            return out

        if target in {"arms", "left_arm", "right_arm"}:
            if pose_lms is not None:
                sides = []
                if target in {"arms", "left_arm"}:
                    sides.append(("left_arm", (LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST)))
                if target in {"arms", "right_arm"}:
                    sides.append(("right_arm", (RIGHT_SHOULDER, RIGHT_ELBOW, RIGHT_WRIST)))
                for label, indices in sides:
                    region = self._pose_region(target, label, pose_lms, indices, w, h, 2)
                    if region:
                        out.append(region)
            return out

        if target in {"legs", "left_leg", "right_leg"}:
            if pose_lms is not None:
                sides = []
                if target in {"legs", "left_leg"}:
                    sides.append(("left_leg", (LEFT_HIP, LEFT_KNEE, LEFT_ANKLE)))
                if target in {"legs", "right_leg"}:
                    sides.append(("right_leg", (RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE)))
                for label, indices in sides:
                    region = self._pose_region(target, label, pose_lms, indices, w, h, 2)
                    if region:
                        out.append(region)
            return out

        if target in {"feet", "left_foot", "right_foot"}:
            if pose_lms is not None:
                sides = []
                if target in {"feet", "left_foot"}:
                    sides.append(("left_foot", (LEFT_ANKLE, LEFT_HEEL, LEFT_FOOT_INDEX)))
                if target in {"feet", "right_foot"}:
                    sides.append(("right_foot", (RIGHT_ANKLE, RIGHT_HEEL, RIGHT_FOOT_INDEX)))
                for label, indices in sides:
                    region = self._pose_region(target, label, pose_lms, indices, w, h, 2)
                    if region:
                        out.append(region)
            return out

        return out


def capability_report() -> dict[str, Any]:
    """Return runtime information without loading heavy models."""
    info: dict[str, Any] = {"mediapipe": None, "opencv": None, "numpy": None}
    try:
        import mediapipe  # type: ignore

        info["mediapipe"] = getattr(mediapipe, "__version__", "unknown")
    except Exception as exc:
        info["mediapipe_error"] = str(exc)
    try:
        import cv2

        info["opencv"] = cv2.__version__
    except Exception as exc:
        info["opencv_error"] = str(exc)
    try:
        import numpy

        info["numpy"] = numpy.__version__
    except Exception as exc:
        info["numpy_error"] = str(exc)
    return info