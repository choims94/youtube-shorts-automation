"""
다이나믹 모자이크 — 클라이맥스 구간용 다중 이미지 합성
"""

import logging
import cv2
import numpy as np
from pathlib import Path
from typing import List, Optional


class DynamicMosaicComposer:
    """클라이맥스 구간 — 여러 이미지 조합 + 강조 효과"""

    def __init__(self, width: int = 1080, height: int = 1920):
        self.width = width
        self.height = height
        self.logger = logging.getLogger(self.__class__.__name__)

    def compose(
        self,
        image_paths: List[str],
        layout: str = "stacked",
        overlay_text: Optional[str] = None,
    ) -> np.ndarray:
        """여러 이미지를 조합하여 하나의 프레임 생성"""
        if not image_paths:
            return np.zeros((self.height, self.width, 3), dtype=np.uint8)

        if layout == "stacked":
            return self._stacked_layout(image_paths, overlay_text)
        elif layout == "grid":
            return self._grid_layout(image_paths, overlay_text)
        else:
            return self._stacked_layout(image_paths, overlay_text)

    def _stacked_layout(
        self, paths: List[str], overlay_text: Optional[str] = None
    ) -> np.ndarray:
        """세로 쌓기 레이아웃"""
        canvas = np.full((self.height, self.width, 3), 0, dtype=np.uint8)

        max_images = min(3, len(paths))
        slot_height = self.height // (max_images + 1)

        for i in range(max_images):
            img = self._load_and_resize(paths[i], self.width, slot_height)
            y_offset = i * slot_height + (slot_height - img.shape[0]) // 2
            canvas[y_offset:y_offset + img.shape[0], :img.shape[1]] = img

        if overlay_text:
            canvas = self._add_text_overlay(canvas, overlay_text)

        return canvas

    def _grid_layout(
        self, paths: List[str], overlay_text: Optional[str] = None
    ) -> np.ndarray:
        """그리드 레이아웃"""
        canvas = np.full((self.height, self.width, 3), 0, dtype=np.uint8)
        max_images = min(4, len(paths))
        cols = 2
        rows = (max_images + cols - 1) // cols

        cell_w = self.width // cols
        cell_h = self.height // (rows + 1)

        for i, path in enumerate(paths[:max_images]):
            row, col = divmod(i, cols)
            img = self._load_and_resize(path, cell_w, cell_h)
            y = row * cell_h + (cell_h - img.shape[0]) // 2
            x = col * cell_w + (cell_w - img.shape[1]) // 2
            canvas[y:y+img.shape[0], x:x+img.shape[1]] = img

        if overlay_text:
            canvas = self._add_text_overlay(canvas, overlay_text)

        return canvas

    def _load_and_resize(self, path: str, max_w: int, max_h: int) -> np.ndarray:
        try:
            img = cv2.imread(str(path))
            if img is None:
                return np.zeros((max_h, max_w, 3), dtype=np.uint8)
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            h, w = img.shape[:2]
            scale = min(max_w / w, max_h / h)
            new_w, new_h = int(w * scale), int(h * scale)
            return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        except Exception as e:
            self.logger.error(f"이미지 로드 실패: {e}")
            return np.zeros((max_h, max_w, 3), dtype=np.uint8)

    def _add_text_overlay(self, canvas: np.ndarray, text: str) -> np.ndarray:
        """테두리 있는 텍스트 오버레이 추가"""
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.5
        thickness = 3

        (text_w, text_h), baseline = cv2.getTextSize(text, font, font_scale, thickness)
        x = (self.width - text_w) // 2
        y = self.height - 100

        padding = 20
        cv2.rectangle(
            canvas,
            (x - padding, y - text_h - padding),
            (x + text_w + padding, y + baseline + padding),
            (0, 0, 0),
            -1,
        )

        cv2.putText(canvas, text, (x, y), font, font_scale, (0, 0, 0), thickness + 4)
        cv2.putText(canvas, text, (x, y), font, font_scale, (255, 255, 255), thickness)

        return canvas
