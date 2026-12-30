"""MediaPipe-based detector for externally visible human body parts.

Models are created lazily, once per analyzer instance, and reused across frames.
The detector is CPU-friendly and does not require a GPU.

Skeletal targets are approximated from landmarks; they are not pixel-accurate
segmentation masks. Internal organs are intentionally out of scope for v1.
"""

from __future__ import annotations

import os
from typing import Any

from .geometry import points_bbox
from .models import Region
from .targets import (
    CHIN_INDEX,
    FACE_OVAL_INDICES,
    FOREHEAD_INDICES,
    HAND_ALL_INDICES,
    HAND_FINGER_INDICES,
    HAND_FINGER_INDICES as FINGERS,
    HAND_PALM_INDICES,
    HAND_THUMB_INDICES,
    JAW_INDICES,
    LEFT_ANKLE,
    LEFT_CHEEK_INDICES,
    LEFT_EAR_INDICES,
    LEFT_ELBOW,
    LEFT_EYE_INDICES,
    LEFT_FOOT_INDEX,
    LEFT_HEEL,
    LEFT_HIP,
    LEFT_KNEE,
    LEFT_SHOULDER,
    LEFT_EYEBROW_INDICES,
    LEFT_WRIST,
    MOUTH_INDICES,
    NOSE_INDICES,
    RIGHT_ANKLE,
    RIGHT_CHEEK_INDICES,
    RIGHT_EAR_INDICES,
    RIGHT_ELBOW,
    RIGHT_EYE_INDICES,
    RIGHT_FOOT_INDEX,
    RIGHT_HEEL,
    RIGHT_HIP,
    RIGHT_KNEE,
    RIGHT_SHOULDER,
    RIGHT_EYEBROW_INDICES,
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
        if targets_need_face(targets):
            face_lms = self._detect_face(rgb)
        if targets_need_pose(targets):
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
        confidence: float = 0.95,
        min_points: int = 2,
    ) -> Region | None:
        pts = self._norm_points(landmarks, indices, w, h)
        if len(pts) < min_points:
            return None
        return Region(
            target=target,
            label=label,
            bbox=points_bbox(pts),
            confidence=confidence,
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
        note: str = "",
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
            note=note,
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

        # Head / face -------------------------------------------------
        if target in {"face", "head", "forehead", "eyebrows", "left_eyebrow",
                       "right_eyebrow", "eyes", "left_eye", "right_eye", "cheeks",
                       "left_cheek", "right_cheek", "nose", "mouth", "chin", "jaw",
                       "ears", "left_ear", "right_ear"}:
            out.extend(self._face_regions(target, face_lms, w, h))
            return out

        # Neck / torso ------------------------------------------------
        if target in {"neck", "shoulders", "chest", "abdomen", "back", "waist",
                      "hips", "pelvis", "buttocks", "armpits", "torso", "upper_body",
                      "body"}:
            out.extend(self._pose_torso_regions(target, pose_lms, face_lms, w, h))
            return out

        # Arms / hands ------------------------------------------------
        if target in {"arms", "left_arm", "right_arm", "upper_arm", "left_upper_arm",
                      "right_upper_arm", "forearms", "left_forearm", "right_forearm",
                      "elbows", "left_elbow", "right_elbow", "wrists", "left_wrist",
                      "right_wrist"}:
            out.extend(self._pose_limb_regions(target, pose_lms, w, h))
            return out

        if target in {"hands", "left_hand", "right_hand", "palms", "left_palm",
                      "right_palm", "fingers", "left_fingers", "right_fingers",
                      "thumbs", "left_thumb", "right_thumb"}:
            out.extend(self._hand_regions(target, hand_result, w, h))
            return out

        # Legs / feet ------------------------------------------------
        out.extend(self._pose_leg_regions(target, pose_lms, w, h))
        return out

    # ------------------------------------------------------------------
    # FaceMesh groups
    # ------------------------------------------------------------------
    def _face_regions(self, target: str, face_lms: Any, w: int, h: int) -> list[Region]:
        if face_lms is None:
            return []
        out: list[Region] = []
        add = self._face_region

        if target == "face":
            r = add("face", "face", FACE_OVAL_INDICES, face_lms, w, h)
            if r: out.append(r)
            return out
        if target == "head":
            pts = self._norm_points(face_lms, FACE_OVAL_INDICES, w, h)
            pts += self._norm_points(face_lms, LEFT_EAR_INDICES, w, h)
            pts += self._norm_points(face_lms, RIGHT_EAR_INDICES, w, h)
            if len(pts) >= 2:
                out.append(Region(
                    target="head", label="head", bbox=points_bbox(pts),
                    confidence=0.9, precision="landmark", points_used=len(pts),
                ))
            return out
        if target == "forehead":
            r = add("forehead", "forehead", FOREHEAD_INDICES, face_lms, w, h, confidence=0.88)
            if r: out.append(r)
            return out
        if target == "eyebrows":
            for label, idx in (("left_eyebrow", LEFT_EYEBROW_INDICES),
                               ("right_eyebrow", RIGHT_EYEBROW_INDICES)):
                r = add("eyebrows", label, idx, face_lms, w, h, confidence=0.85)
                if r: out.append(r)
            return out
        if target == "left_eyebrow":
            r = add(target, "left_eyebrow", LEFT_EYEBROW_INDICES, face_lms, w, h, confidence=0.85)
            if r: out.append(r)
            return out
        if target == "right_eyebrow":
            r = add(target, "right_eyebrow", RIGHT_EYEBROW_INDICES, face_lms, w, h, confidence=0.85)
            if r: out.append(r)
            return out
        if target == "eyes":
            for label, idx in (("left_eye", LEFT_EYE_INDICES), ("right_eye", RIGHT_EYE_INDICES)):
                r = add("eyes", label, idx, face_lms, w, h)
                if r: out.append(r)
            return out
        if target == "left_eye":
            r = add(target, "left_eye", LEFT_EYE_INDICES, face_lms, w, h)
            if r: out.append(r)
            return out
        if target == "right_eye":
            r = add(target, "right_eye", RIGHT_EYE_INDICES, face_lms, w, h)
            if r: out.append(r)
            return out
        if target == "cheeks":
            for label, idx in (("left_cheek", LEFT_CHEEK_INDICES), ("right_cheek", RIGHT_CHEEK_INDICES)):
                r = add("cheeks", label, idx, face_lms, w, h, confidence=0.82)
                if r: out.append(r)
            return out
        if target == "left_cheek":
            r = add(target, "left_cheek", LEFT_CHEEK_INDICES, face_lms, w, h, confidence=0.82)
            if r: out.append(r)
            return out
        if target == "right_cheek":
            r = add(target, "right_cheek", RIGHT_CHEEK_INDICES, face_lms, w, h, confidence=0.82)
            if r: out.append(r)
            return out
        if target == "nose":
            r = add("nose", "nose", NOSE_INDICES, face_lms, w, h)
            if r: out.append(r)
            return out
        if target == "mouth":
            r = add("mouth", "mouth", MOUTH_INDICES, face_lms, w, h)
            if r: out.append(r)
            return out
        if target == "chin":
            chin_idx = (CHIN_INDEX, 148, 150, 176, 136, 172, 58)
            r = add("chin", "chin", chin_idx, face_lms, w, h, precision="landmark", confidence=0.8, min_points=2)
            if r: out.append(r)
            return out
        if target == "jaw":
            r = add("jaw", "jaw", JAW_INDICES, face_lms, w, h, precision="approx", confidence=0.82)
            if r: out.append(r)
            return out
        if target == "ears":
            for label, idx in (("left_ear", LEFT_EAR_INDICES), ("right_ear", RIGHT_EAR_INDICES)):
                r = add("ears", label, idx, face_lms, w, h, precision="approx",
                        note="Estimated from face-mesh side contours.")
                if r: out.append(r)
            return out
        if target in {"left_ear", "right_ear"}:
            idx = LEFT_EAR_INDICES if target == "left_ear" else RIGHT_EAR_INDICES
            r = add(target, target, idx, face_lms, w, h, precision="approx",
                    note="Estimated from face-mesh side contours.")
            if r: out.append(r)
        return out

    # ------------------------------------------------------------------
    # Pose groups: neck / torso
    # ------------------------------------------------------------------
    def _pose_torso_regions(
        self, target: str, pose_lms: Any, face_lms: Any, w: int, h: int
    ) -> list[Region]:
        if pose_lms is None:
            return []
        note = "Skeletal approximation; skin/body contour is not segmented."
        out: list[Region] = []
        shoulders = (LEFT_SHOULDER, RIGHT_SHOULDER)
        hips = (LEFT_HIP, RIGHT_HIP)

        if target == "neck":
            pts: list[tuple[float, float]] = []
            if face_lms is not None:
                pts.extend(self._norm_points(face_lms, (CHIN_INDEX,), w, h))
            shoulder_pts, _ = self._visible_pose_points(pose_lms, shoulders, w, h)
            pts.extend(shoulder_pts)
            if len(pts) >= 2:
                out.append(Region(
                    target="neck", label="neck", bbox=points_bbox(pts),
                    confidence=0.8, precision="landmark", points_used=len(pts),
                ))
            return out

        if target == "shoulders":
            r = self._pose_region(target, "shoulders", pose_lms, shoulders, w, h, 2)
            if r: out.append(r)
            return out
        if target == "chest":
            r = self._pose_region(target, "chest", pose_lms, shoulders + hips, w, h, 3, note=note)
            if r: out.append(r)
            return out
        if target == "abdomen":
            r = self._pose_region(target, "abdomen", pose_lms, shoulders + hips, w, h, 3, note=note)
            if r: out.append(r)
            return out
        if target == "back":
            r = self._pose_region(target, "back", pose_lms, shoulders + hips, w, h, 3, note=note)
            if r: out.append(r)
            return out
        if target == "waist":
            r = self._pose_region(target, "waist", pose_lms, shoulders + hips, w, h, 3, note=note)
            if r: out.append(r)
            return out
        if target == "hips":
            r = self._pose_region(target, "hips", pose_lms, hips, w, h, 2, note=note)
            if r: out.append(r)
            return out
        if target == "pelvis":
            r = self._pose_region(target, "pelvis", pose_lms, hips, w, h, 2, note=note)
            if r: out.append(r)
            return out
        if target == "buttocks":
            r = self._pose_region(target, "buttocks", pose_lms, hips, w, h, 2, note=note)
            if r: out.append(r)
            return out
        if target == "armpits":
            for label, indices in (("left_armpit", (LEFT_SHOULDER, LEFT_ELBOW)),
                                  ("right_armpit", (RIGHT_SHOULDER, RIGHT_ELBOW))):
                r = self._pose_region(target, label, pose_lms, indices, w, h, 2, note=note)
                if r: out.append(r)
            return out
        if target == "torso":
            r = self._pose_region(target, "torso", pose_lms, shoulders + hips, w, h, 3)
            if r: out.append(r)
            return out
        if target == "upper_body":
            extra: list[tuple[float, float]] = []
            if face_lms is not None:
                extra = self._norm_points(face_lms, FACE_OVAL_INDICES, w, h)
            r = self._pose_region(
                target, "upper_body", pose_lms,
                (0, 2, 5, 7, 8, 9, 10) + shoulders + (LEFT_ELBOW, RIGHT_ELBOW, LEFT_WRIST, RIGHT_WRIST) + hips,
                w, h, 3, extra_points=extra,
            )
            if r: out.append(r)
            return out

        # body
        all_indices = tuple(range(33))
        pts, confidence = self._visible_pose_points(pose_lms, all_indices, w, h)
        core_visible = any(
            idx < len(pose_lms) and float(getattr(pose_lms[idx], "visibility", 1.0)) >= self.min_visibility
            for idx in (LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP)
        )
        if len(pts) >= 6 and core_visible:
            out.append(Region(
                target="body", label="body", bbox=points_bbox(pts),
                confidence=confidence, precision="pose", points_used=len(pts),
            ))
        return out

    # ------------------------------------------------------------------
    # Pose groups: arms
    # ------------------------------------------------------------------
    def _pose_limb_regions(self, target: str, pose_lms: Any, w: int, h: int) -> list[Region]:
        if pose_lms is None:
            return []

        side = None
        suffix = target
        if target.startswith("left_"):
            side, suffix = "left", target[5:]
        elif target.startswith("right_"):
            side, suffix = "right", target[6:]

        group_aliases = {
            "arm": "arms", "upper_arm": "upper_arm", "forearm": "forearms",
            "elbow": "elbows", "wrist": "wrists",
        }
        group = group_aliases.get(suffix, suffix)
        group_indices: dict[str, dict[str, tuple[int, ...]]] = {
            "arms": {"left": (LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST),
                     "right": (RIGHT_SHOULDER, RIGHT_ELBOW, RIGHT_WRIST)},
            "upper_arm": {"left": (LEFT_SHOULDER, LEFT_ELBOW),
                           "right": (RIGHT_SHOULDER, RIGHT_ELBOW)},
            "forearms": {"left": (LEFT_ELBOW, LEFT_WRIST),
                         "right": (RIGHT_ELBOW, RIGHT_WRIST)},
            "elbows": {"left": (LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST),
                       "right": (RIGHT_SHOULDER, RIGHT_ELBOW, RIGHT_WRIST)},
            "wrists": {"left": (LEFT_ELBOW, LEFT_WRIST),
                       "right": (RIGHT_ELBOW, RIGHT_WRIST)},
        }
        if group not in group_indices:
            return []

        sides = [side] if side else ["left", "right"]
        out: list[Region] = []
        for side_name in sides:
            indices = group_indices[group][side_name]
            region = self._pose_region(target, f"{side_name}_{group}", pose_lms, indices, w, h, 1)
            if region:
                out.append(region)
        return out

    # ------------------------------------------------------------------
    # Hand groups
    # ------------------------------------------------------------------
    def _hand_regions(self, target: str, hand_result: Any, w: int, h: int) -> list[Region]:
        if hand_result is None:
            return []
        group_indices: dict[str, tuple[int, ...]] = {
            "hands": HAND_ALL_INDICES,
            "palms": HAND_PALM_INDICES,
            "fingers": FINGERS,
            "thumbs": HAND_THUMB_INDICES,
        }
        aggregate = {
            "hands": "hands", "palms": "palms", "fingers": "fingers", "thumbs": "thumbs",
        }
        side_group = {
            "left_hand": ("hands", "left"), "right_hand": ("hands", "right"),
            "left_palm": ("palms", "left"), "right_palm": ("palms", "right"),
            "left_fingers": ("fingers", "left"), "right_fingers": ("fingers", "right"),
            "left_thumb": ("thumbs", "left"), "right_thumb": ("thumbs", "right"),
        }
        group = aggregate.get(target)
        side = None
        if target in side_group:
            group, side = side_group[target]
        indices = group_indices[group]
        out: list[Region] = []

        for index, hand_landmarks in enumerate(hand_result.multi_hand_landmarks):
            pts = self._norm_points(hand_landmarks.landmark, indices, w, h)
            if len(pts) < 2:
                continue
            label = "hand"
            confidence = 0.8
            try:
                classification = hand_result.multi_handedness[index].classification[0]
                label = "left_hand" if classification.label.lower() == "left" else "right_hand"
                confidence = float(classification.score)
            except Exception:
                pass
            if side and label != f"{side}_hand":
                continue
            display_label = f"{label}_{group}" if group != "hands" else label
            if confidence < self.min_detection_confidence:
                continue
            out.append(Region(
                target=target,
                label=display_label,
                bbox=points_bbox(pts),
                confidence=confidence,
                precision="hand",
                points_used=len(pts),
                note="Handedness is estimated and may be mirrored.",
            ))
        return out

    # ------------------------------------------------------------------
    # Pose groups: legs / feet
    # ------------------------------------------------------------------
    def _pose_leg_regions(self, target: str, pose_lms: Any, w: int, h: int) -> list[Region]:
        if pose_lms is None:
            return []

        side = None
        suffix = target
        if target.startswith("left_"):
            side, suffix = "left", target[5:]
        elif target.startswith("right_"):
            side, suffix = "right", target[6:]

        group_aliases = {
            "leg": "legs", "thigh": "thighs", "knee": "knees", "calf": "calves",
            "shin": "shins", "ankle": "ankles", "foot": "feet", "toe": "toes",
            "heel": "heels", "sole": "soles",
        }
        group = group_aliases.get(suffix, suffix)
        group_index_order: dict[str, tuple[int, ...]] = {
            "legs": (LEFT_HIP, LEFT_KNEE, LEFT_ANKLE),
            "thighs": (LEFT_HIP, LEFT_KNEE),
            "knees": (LEFT_HIP, LEFT_KNEE, LEFT_ANKLE),
            "calves": (LEFT_KNEE, LEFT_ANKLE),
            "shins": (LEFT_KNEE, LEFT_ANKLE),
            "ankles": (LEFT_KNEE, LEFT_ANKLE),
            "feet": (LEFT_ANKLE, LEFT_HEEL, LEFT_FOOT_INDEX),
            "toes": (LEFT_ANKLE, LEFT_HEEL, LEFT_FOOT_INDEX),
            "heels": (LEFT_ANKLE, LEFT_HEEL, LEFT_FOOT_INDEX),
            "soles": (LEFT_ANKLE, LEFT_HEEL, LEFT_FOOT_INDEX),
        }
        if group not in group_index_order:
            return []

        sides = [side] if side else ["left", "right"]
        mirror = {
            LEFT_SHOULDER: RIGHT_SHOULDER, LEFT_ELBOW: RIGHT_ELBOW, LEFT_WRIST: RIGHT_WRIST,
            LEFT_HIP: RIGHT_HIP, LEFT_KNEE: RIGHT_KNEE, LEFT_ANKLE: RIGHT_ANKLE,
            LEFT_HEEL: RIGHT_HEEL, LEFT_FOOT_INDEX: RIGHT_FOOT_INDEX,
        }
        out: list[Region] = []
        for side_name in sides:
            base_indices = group_index_order[group]
            if side_name == "right":
                indices = tuple(mirror[idx] for idx in base_indices)
            else:
                indices = base_indices
            note = ""
            if group in {"soles", "toes", "heels"}:
                note = "Visible only when the body part faces the camera."
            region = self._pose_region(target, f"{side_name}_{group}", pose_lms, indices, w, h, 1, note=note)
            if region:
                out.append(region)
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