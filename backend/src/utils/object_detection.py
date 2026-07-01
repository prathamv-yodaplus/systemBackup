import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

import cv2
import numpy as np
from ultralytics import YOLO

from src import logger


@dataclass
class Detection:
    class_name: str
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int
    xn: float
    yn: float
    wn: float
    hn: float


class ObjectDetection:
    def __init__(self, model_path: str = "yolov8n.pt"):
        logger.info("Loading YOLO model: %s", model_path)
        self._model = YOLO(model_path)
        self._lock  = threading.Lock()

    def detect(self, img: np.ndarray, save_path: str = "") -> list[Detection]:
        with self._lock:
            results = self._model(img, verbose=False)

        detections: list[Detection] = []
        for result in results:
            if save_path:
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                cv2.imwrite(save_path, result.plot())
                logger.debug("DETECT VIS  saved=%s", save_path)

            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                xn, yn, wn, hn  = box.xywhn[0].tolist()
                confidence       = box.conf[0].item()
                class_id         = int(box.cls[0].item())
                class_name       = result.names[class_id]

                logger.debug("DETECT  class=%s  conf=%.2f  box=[%d,%d,%d,%d]",
                             class_name, confidence, int(x1), int(y1), int(x2), int(y2))

                detections.append(Detection(
                    class_name=class_name, confidence=confidence,
                    x1=int(x1), y1=int(y1), x2=int(x2), y2=int(y2),
                    xn=xn, yn=yn, wn=wn, hn=hn,
                ))

        return detections

    @staticmethod
    def filter_detections(
        detections: list[Detection],
        min_area_ratio: float = 0.01,
    ) -> list[tuple[int, int, int, int]]:
        boxes = []
        for d in detections:
            if d.wn * d.hn >= min_area_ratio:
                boxes.append((d.x1, d.y1, d.x2, d.y2))
            else:
                logger.debug("FILTER DROP  class=%s  area=%.4f  min=%.4f",
                             d.class_name, d.wn * d.hn, min_area_ratio)
        return boxes

    @staticmethod
    def crop_objects(
        img: np.ndarray,
        boxes: list[tuple[int, int, int, int]],
    ) -> list[np.ndarray]:
        h, w = img.shape[:2]
        crops = []
        for (x1, y1, x2, y2) in boxes:
            x1 = max(0, x1); y1 = max(0, y1)
            x2 = min(w, x2); y2 = min(h, y2)
            crops.append(img[y1:y2, x1:x2].copy())
        return crops

    def detect_and_crop(
        self,
        img: np.ndarray,
        min_area_ratio: float = 0.01,
        max_workers: int = 4,
    ) -> list[np.ndarray]:
        detections = self.detect(img)
        boxes      = self.filter_detections(detections, min_area_ratio)

        if not boxes:
            return []

        def _crop_one(box):
            return self.crop_objects(img, [box])[0]

        crops: list[np.ndarray] = [None] * len(boxes)
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_crop_one, box): i for i, box in enumerate(boxes)}
            for future in as_completed(futures):
                crops[futures[future]] = future.result()

        return crops


detector = ObjectDetection()
