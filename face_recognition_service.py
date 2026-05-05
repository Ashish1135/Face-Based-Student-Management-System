import os
import pickle
import tempfile
from datetime import datetime

import cv2
import numpy as np
from deepface import DeepFace
from PIL import Image

from config import Config


class FaceValidationError(ValueError):
    pass


class FaceRecognitionService:
    MIN_FACE_IMAGES = getattr(Config, "FACE_MIN_IMAGES", 1)
    MAX_FACE_IMAGES = getattr(Config, "FACE_MAX_IMAGES", 5)
    MAX_IMAGE_SIDE = 960

    MODEL_THRESHOLDS = {
        "cosine": {
            "VGG-Face": 0.65,
            "Facenet": 0.55,
            "Facenet512": 0.55,
            "ArcFace": 0.55,
            "OpenFace": 0.55,
            "default": 0.65,
        },
        "euclidean": {
            "VGG-Face": 1.30,
            "Facenet": 10.0,
            "Facenet512": 23.56,
            "ArcFace": 4.15,
            "OpenFace": 0.65,
            "default": 1.0,
        },
        "euclidean_l2": {
            "VGG-Face": 1.25,
            "Facenet": 0.90,
            "Facenet512": 1.10,
            "ArcFace": 1.20,
            "OpenFace": 0.65,
            "default": 1.0,
        },
    }

    def __init__(self):
        self.face_db_folder = Config.FACE_DB_FOLDER
        self.model_name = Config.FACE_RECOGNITION_MODEL
        self.detector_backend = Config.FACE_DETECTOR_BACKEND
        self.distance_metric = Config.FACE_DISTANCE_METRIC
        self.blur_threshold = getattr(Config, "FACE_BLUR_THRESHOLD", 20.0)
        self.identify_margin = getattr(Config, "FACE_IDENTIFY_MARGIN", 0.08)
        self.identify_min_frame_matches = getattr(Config, "FACE_IDENTIFY_MIN_FRAME_MATCHES", 2)
        self.sample_consistency_margin = getattr(Config, "FACE_SAMPLE_CONSISTENCY_MARGIN", 0.12)
        self.duplicate_margin = getattr(Config, "FACE_DUPLICATE_MARGIN", 0.04)
        os.makedirs(self.face_db_folder, exist_ok=True)

    def detect_face(self, image_path):
        try:
            details = self.validate_face_image(image_path)
            return True, details.get("face_count", 0), details["message"]
        except Exception as exc:
            return False, 0, self._friendly_error("Face detection failed", exc)

    def validate_face_image(self, image_path):
        prepared_path = None
        try:
            prepared_path, blur_score = self._preprocess_to_temp_file(image_path)
            faces = DeepFace.extract_faces(
                img_path=prepared_path,
                detector_backend=self.detector_backend,
                enforce_detection=False,
                align=True,
            )
            faces = faces if isinstance(faces, list) else []
            confidence = self._best_face_confidence(faces)
            warnings = []

            if not faces or confidence <= 0:
                warnings.append("Face detector confidence is low; the image will still be accepted.")
            if blur_score < self.blur_threshold:
                warnings.append("Image is slightly blurred; adding more samples will improve accuracy.")
            if len(faces) > 1:
                warnings.append("Multiple face regions were found; the best region will be used.")

            return {
                "success": True,
                "accepted": True,
                "face_count": len(faces),
                "detection_confidence": confidence,
                "blur_score": blur_score,
                "warnings": warnings,
                "message": "Image accepted for face training.",
            }
        except Exception as exc:
            return {
                "success": True,
                "accepted": True,
                "face_count": 0,
                "detection_confidence": 0.0,
                "blur_score": 0.0,
                "warnings": [self._friendly_error("Face validation warning", exc)],
                "message": "Image accepted; registration will use any extractable embedding.",
            }
        finally:
            self._remove_temp_file(prepared_path)

    def register_face(self, student_id, image_paths):
        success, encoding_path, message, _ = self.register_face_multiple(student_id, image_paths)
        return success, encoding_path, message

    def register_face_multiple(self, student_id, image_paths):
        try:
            if isinstance(image_paths, (str, bytes, os.PathLike)):
                image_paths = [image_paths]

            image_paths = list(image_paths)[: self.MAX_FACE_IMAGES]
            if len(image_paths) < self.MIN_FACE_IMAGES:
                return (
                    False,
                    None,
                    f"At least {self.MIN_FACE_IMAGES} face photo is required.",
                    [],
                )

            existing_record = self._load_record(student_id, missing_ok=True)
            stored_embeddings = self._extract_vectors_from_record(existing_record)
            stored_samples = list(existing_record.get("samples", []))
            created_at = existing_record.get("created_at") or datetime.utcnow().isoformat()

            new_embeddings = []
            new_samples = []
            failures = []
            for index, image_path in enumerate(image_paths, start=1):
                try:
                    embedding, details = self._extract_embedding(image_path)
                    new_embeddings.append(embedding)
                    new_samples.append(
                        {
                            "sample_no": len(stored_samples) + len(new_samples) + 1,
                            "model": self.model_name,
                            "distance_metric": self.distance_metric,
                            "created_at": datetime.utcnow().isoformat(),
                            "detection_confidence": details.get("detection_confidence", 0.0),
                            "blur_score": details.get("blur_score", 0.0),
                        }
                    )
                except Exception as exc:
                    failures.append(
                        {
                            "image": index,
                            "message": self._friendly_error("Embedding skipped", exc),
                        }
                    )

            if not new_embeddings:
                return (
                    False,
                    None,
                    "No usable face embedding could be extracted from the submitted image(s).",
                    stored_samples,
                )

            new_embeddings, new_samples, outlier_count = self._filter_consistent_samples(
                new_embeddings,
                new_samples,
            )
            if len(new_embeddings) < self.MIN_FACE_IMAGES:
                return (
                    False,
                    None,
                    (
                        f"At least {self.MIN_FACE_IMAGES} matching face photos are required. "
                        "Capture the same face from slightly different angles and try again."
                    ),
                    stored_samples,
                )

            duplicate = self._find_duplicate_student(student_id, new_embeddings)
            if duplicate:
                return (
                    False,
                    None,
                    (
                        "This face is already registered to another student account. "
                        "Please login with the existing account or contact admin."
                    ),
                    stored_samples,
                )

            all_embeddings = stored_embeddings + new_embeddings
            all_samples = stored_samples + new_samples
            encoding_path = self._encoding_path(student_id)
            record = {
                "student_id": int(student_id),
                "embeddings": all_embeddings,
                "samples": all_samples,
                "model": self.model_name,
                "distance_metric": self.distance_metric,
                "threshold": self._threshold(),
                "created_at": created_at,
                "updated_at": datetime.utcnow().isoformat(),
                "embedding_count": len(all_embeddings),
            }

            with open(encoding_path, "wb") as file_handle:
                pickle.dump(record, file_handle, protocol=pickle.HIGHEST_PROTOCOL)

            self._save_reference_image(student_id, image_paths[0])
            failure_note = f" {len(failures)} image(s) were skipped." if failures else ""
            outlier_note = f" {outlier_count} inconsistent image(s) were ignored." if outlier_count else ""
            return (
                True,
                encoding_path,
                f"Face data updated with {len(new_embeddings)} new embedding(s); {len(all_embeddings)} total stored.{failure_note}{outlier_note}",
                self._public_samples(all_samples, encoding_path),
            )
        except Exception as exc:
            return False, None, self._friendly_error("Face registration failed", exc), []

    def verify_face(self, student_id, image_path):
        try:
            stored_embeddings = self._load_embeddings(student_id)
            if not stored_embeddings:
                return False, 0.0, "No face registered for this student"

            current_embedding, _ = self._extract_embedding(image_path)
            score = self._student_match_score(stored_embeddings, [current_embedding])
            confidence = self._distance_to_confidence(score["decision_distance"])

            if score["match_count"] >= 1 and score["best_distance"] <= self._threshold():
                return (
                    True,
                    confidence,
                    (
                        "Face verified successfully "
                        f"(confidence: {confidence:.2%}, distance: {score['best_distance']:.4f})."
                    ),
                )

            return (
                False,
                confidence,
                (
                    "Face verification failed "
                    f"(confidence: {confidence:.2%}, distance: {score['best_distance']:.4f})."
                ),
            )
        except FileNotFoundError:
            return False, 0.0, "No face registered for this student"
        except Exception as exc:
            return False, 0.0, self._friendly_error("Face verification error", exc)

    def identify_face(self, image_path, student_ids=None):
        return self.identify_faces([image_path], student_ids=student_ids)

    def identify_faces(self, image_paths, student_ids=None):
        try:
            if isinstance(image_paths, (str, bytes, os.PathLike)):
                image_paths = [image_paths]

            current_embeddings = []
            for image_path in image_paths:
                try:
                    current_embedding, _ = self._extract_embedding(image_path)
                    current_embeddings.append(current_embedding)
                except Exception:
                    continue

            if not current_embeddings:
                return False, None, 0.0, "No usable face could be extracted from the submitted image(s)."

            allowed_ids = {int(student_id) for student_id in student_ids} if student_ids is not None else None

            candidates = []

            for encoding_file in self._encoding_files():
                stored_student_id = self._student_id_from_filename(encoding_file)
                if stored_student_id is None:
                    continue
                if allowed_ids is not None and stored_student_id not in allowed_ids:
                    continue

                stored_embeddings = self._load_embeddings(stored_student_id)
                if not stored_embeddings:
                    continue

                score = self._student_match_score(stored_embeddings, current_embeddings)
                score["student_id"] = stored_student_id
                score["sample_count"] = len(stored_embeddings)
                candidates.append(score)

            if not candidates:
                return False, None, 0.0, "No registered faces in database"

            candidates.sort(key=lambda item: (-item["match_count"], item["decision_distance"], item["best_distance"]))
            best = candidates[0]
            second = candidates[1] if len(candidates) > 1 else None
            required_matches = 1 if len(current_embeddings) == 1 else min(
                self.identify_min_frame_matches,
                len(current_embeddings),
            )
            confidence = self._distance_to_confidence(best["decision_distance"])

            if best["match_count"] < required_matches or best["decision_distance"] > self._threshold():
                return (
                    False,
                    None,
                    confidence,
                    (
                        "No matching student found "
                        f"(best confidence: {confidence:.2%}, distance: {best['decision_distance']:.4f})."
                    ),
                )

            if second:
                distance_gap = second["decision_distance"] - best["decision_distance"]
                second_is_close = (
                    second["match_count"] >= required_matches
                    or second["decision_distance"] <= self._threshold() + self.identify_margin
                )
                if second_is_close and distance_gap < self.identify_margin:
                    return (
                        False,
                        None,
                        confidence,
                        (
                            "Face match is ambiguous. Please scan again with your face centered "
                            "or add more face samples from your profile."
                        ),
                    )

            return (
                True,
                best["student_id"],
                confidence,
                (
                    "Student identified "
                    f"(confidence: {confidence:.2%}, distance: {best['decision_distance']:.4f}, "
                    f"frames: {best['match_count']}/{len(current_embeddings)}, samples: {best['sample_count']})."
                ),
            )

        except Exception as exc:
            return False, None, 0.0, self._friendly_error("Face identification error", exc)

    def _student_match_score(self, stored_embeddings, current_embeddings):
        threshold = self._threshold()
        best_distances = []
        matched_distances = []

        for current_embedding in current_embeddings:
            distances = sorted(
                self._calculate_distance(stored_embedding, current_embedding)
                for stored_embedding in stored_embeddings
            )
            if not distances:
                continue

            best_distance = distances[0]
            best_distances.append(best_distance)
            if best_distance <= threshold:
                matched_distances.append(best_distance)

        if matched_distances:
            decision_distance = float(np.mean(matched_distances))
        elif best_distances:
            decision_distance = float(np.mean(best_distances))
        else:
            decision_distance = float("inf")

        return {
            "best_distance": min(best_distances) if best_distances else float("inf"),
            "decision_distance": decision_distance,
            "match_count": len(matched_distances),
        }

    def _filter_consistent_samples(self, embeddings, samples):
        if len(embeddings) <= 2:
            return embeddings, samples, 0

        consistency_threshold = self._threshold() + self.sample_consistency_margin
        keep_indexes = []
        for index, embedding in enumerate(embeddings):
            nearest_distance = min(
                self._calculate_distance(embedding, other)
                for other_index, other in enumerate(embeddings)
                if other_index != index
            )
            if nearest_distance <= consistency_threshold:
                keep_indexes.append(index)

        if len(keep_indexes) == len(embeddings):
            return embeddings, samples, 0

        return (
            [embeddings[index] for index in keep_indexes],
            [samples[index] for index in keep_indexes],
            len(embeddings) - len(keep_indexes),
        )

    def _find_duplicate_student(self, student_id, new_embeddings):
        duplicate_threshold = max(self._threshold() - self.duplicate_margin, 0.0)
        for encoding_file in self._encoding_files():
            stored_student_id = self._student_id_from_filename(encoding_file)
            if stored_student_id is None or int(stored_student_id) == int(student_id):
                continue

            stored_embeddings = self._load_embeddings(stored_student_id)
            for new_embedding in new_embeddings:
                for stored_embedding in stored_embeddings:
                    if self._calculate_distance(new_embedding, stored_embedding) <= duplicate_threshold:
                        return stored_student_id
        return None

    def delete_face_data(self, student_id):
        try:
            paths = [
                self._encoding_path(student_id),
                os.path.join(self.face_db_folder, f"student_{student_id}_reference.jpg"),
            ]
            deleted = False
            for path in paths:
                if os.path.exists(path):
                    os.remove(path)
                    deleted = True
            if deleted:
                return True, "Face data deleted successfully"
            return False, "No face data found for this student"
        except Exception as exc:
            return False, f"Error deleting face data: {str(exc)}"

    def get_face_image(self, student_id):
        image_path = os.path.join(self.face_db_folder, f"student_{student_id}_reference.jpg")
        return image_path if os.path.exists(image_path) else None

    def get_face_metadata(self, student_id):
        record = self._load_record(student_id, missing_ok=True)
        return self._public_samples(record.get("samples", []), self._encoding_path(student_id))

    def _extract_embedding(self, image_path):
        prepared_path = None
        try:
            prepared_path, blur_score = self._preprocess_to_temp_file(image_path)
            representation = DeepFace.represent(
                img_path=prepared_path,
                model_name=self.model_name,
                detector_backend=self.detector_backend,
                enforce_detection=False,
                align=True,
            )

            if not representation:
                raise FaceValidationError("No face embedding could be extracted.")

            item = self._best_representation(representation)
            embedding = item.get("embedding")
            if not embedding:
                raise FaceValidationError("No face embedding could be extracted.")

            return [float(value) for value in embedding], {
                "detection_confidence": self._representation_confidence(item),
                "blur_score": blur_score,
            }
        finally:
            self._remove_temp_file(prepared_path)

    def _preprocess_to_temp_file(self, image_path):
        image = cv2.imread(str(image_path))
        if image is None:
            raise FaceValidationError("Invalid image file.")

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        height, width = image.shape[:2]
        max_side = max(height, width)
        if max_side > self.MAX_IMAGE_SIDE:
            scale = self.MAX_IMAGE_SIDE / max_side
            image = cv2.resize(
                image,
                (max(1, int(width * scale)), max(1, int(height * scale))),
                interpolation=cv2.INTER_AREA,
            )

        image = self._normalize_lighting(image)
        temp_file = tempfile.NamedTemporaryFile(
            suffix=".jpg",
            prefix="face_preprocessed_",
            dir=self.face_db_folder,
            delete=False,
        )
        temp_file.close()
        cv2.imwrite(temp_file.name, image, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        return temp_file.name, blur_score

    def _normalize_lighting(self, image):
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        lightness, channel_a, channel_b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        normalized_lightness = clahe.apply(lightness)
        normalized = cv2.merge((normalized_lightness, channel_a, channel_b))
        return cv2.cvtColor(normalized, cv2.COLOR_LAB2BGR)

    def _best_face_confidence(self, faces):
        if not faces:
            return 0.0
        return max(self._face_confidence(face) for face in faces)

    def _face_confidence(self, face):
        confidence = face.get("confidence") if isinstance(face, dict) else None
        if confidence is None:
            confidence = face.get("face_confidence") if isinstance(face, dict) else None
        if confidence is None:
            return 0.0
        confidence = float(confidence)
        return confidence / 100.0 if confidence > 1.0 else confidence

    def _best_representation(self, representation):
        if not isinstance(representation, list):
            raise FaceValidationError("Invalid face embedding response.")
        return max(representation, key=self._representation_confidence)

    def _representation_confidence(self, item):
        if not isinstance(item, dict):
            return 0.0
        confidence = item.get("face_confidence", item.get("confidence", 0.0))
        confidence = float(confidence or 0.0)
        return confidence / 100.0 if confidence > 1.0 else confidence

    def _load_record(self, student_id, missing_ok=False):
        encoding_path = self._encoding_path(student_id)
        if not os.path.exists(encoding_path):
            if missing_ok:
                return {}
            raise FileNotFoundError(encoding_path)

        with open(encoding_path, "rb") as file_handle:
            stored_data = pickle.load(file_handle)

        if isinstance(stored_data, dict):
            return stored_data
        return {"student_id": int(student_id), "embeddings": [stored_data]}

    def _load_embeddings(self, student_id):
        return self._extract_vectors_from_record(self._load_record(student_id))

    def _extract_vectors_from_record(self, stored_data):
        if not stored_data:
            return []
        if "embeddings" in stored_data:
            return [self._coerce_embedding(item) for item in stored_data["embeddings"] if item is not None]
        if "embedding" in stored_data:
            return [self._coerce_embedding(stored_data["embedding"])]
        return []

    def _coerce_embedding(self, item):
        if isinstance(item, dict):
            item = item.get("embedding") or item.get("vector") or item.get("values")
        return [float(value) for value in item]

    def _public_samples(self, samples, encoding_path):
        public_samples = []
        for sample in samples:
            public_sample = dict(sample)
            public_sample["storage"] = "pickle"
            public_sample["path"] = encoding_path
            public_samples.append(public_sample)
        return public_samples

    def _encoding_files(self):
        return [
            filename
            for filename in os.listdir(self.face_db_folder)
            if filename.startswith("student_") and filename.endswith("_encoding.pkl")
        ]

    def _student_id_from_filename(self, filename):
        try:
            return int(filename.split("_")[1])
        except (IndexError, ValueError):
            return None

    def _encoding_path(self, student_id):
        return os.path.join(self.face_db_folder, f"student_{student_id}_encoding.pkl")

    def _save_reference_image(self, student_id, image_path):
        image_save_path = os.path.join(
            self.face_db_folder, f"student_{student_id}_reference.jpg"
        )
        with Image.open(image_path) as image:
            image = image.convert("RGB")
            image.thumbnail((224, 224))
            canvas = Image.new("RGB", (224, 224), (0, 0, 0))
            offset = ((224 - image.width) // 2, (224 - image.height) // 2)
            canvas.paste(image, offset)
            canvas.save(image_save_path, "JPEG", quality=95)

    def _calculate_distance(self, embedding1, embedding2):
        if self.distance_metric == "cosine":
            return self._cosine_distance(embedding1, embedding2)
        if self.distance_metric == "euclidean":
            return self._euclidean_distance(embedding1, embedding2)
        return self._euclidean_l2_distance(embedding1, embedding2)

    def _threshold(self):
        env_threshold = os.environ.get("FACE_RECOGNITION_THRESHOLD")
        configured_threshold = getattr(Config, "FACE_RECOGNITION_THRESHOLD", None)
        if env_threshold is not None:
            return float(env_threshold)
        if self.distance_metric == "cosine" and configured_threshold is not None:
            return float(configured_threshold)

        metric_thresholds = self.MODEL_THRESHOLDS.get(
            self.distance_metric, self.MODEL_THRESHOLDS["cosine"]
        )
        return float(metric_thresholds.get(self.model_name, metric_thresholds["default"]))

    def _distance_to_confidence(self, distance):
        if self.distance_metric == "cosine":
            return float(np.clip(1.0 - distance, 0.0, 1.0))

        threshold = max(self._threshold(), 1e-9)
        return float(np.clip(1.0 - (distance / (threshold * 2.0)), 0.0, 1.0))

    def _cosine_distance(self, embedding1, embedding2):
        embedding1 = np.asarray(embedding1, dtype=np.float32)
        embedding2 = np.asarray(embedding2, dtype=np.float32)
        norm_product = np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
        if norm_product == 0:
            return 1.0
        similarity = np.dot(embedding1, embedding2) / norm_product
        return float(1.0 - similarity)

    def _euclidean_distance(self, embedding1, embedding2):
        embedding1 = np.asarray(embedding1, dtype=np.float32)
        embedding2 = np.asarray(embedding2, dtype=np.float32)
        return float(np.linalg.norm(embedding1 - embedding2))

    def _euclidean_l2_distance(self, embedding1, embedding2):
        embedding1 = np.asarray(embedding1, dtype=np.float32)
        embedding2 = np.asarray(embedding2, dtype=np.float32)
        embedding1_norm = np.linalg.norm(embedding1)
        embedding2_norm = np.linalg.norm(embedding2)
        if embedding1_norm == 0 or embedding2_norm == 0:
            return float("inf")
        embedding1 = embedding1 / embedding1_norm
        embedding2 = embedding2 / embedding2_norm
        return float(np.linalg.norm(embedding1 - embedding2))

    def _remove_temp_file(self, path):
        if path and os.path.exists(path):
            os.remove(path)

    def _friendly_error(self, prefix, exc):
        error_msg = str(exc)
        lower = error_msg.lower()
        if "vgg_face_weights" in lower or "downloading" in lower:
            return (
                "Face recognition model is initializing. "
                "Please try again in a moment."
            )
        return f"{prefix}: {error_msg}"
