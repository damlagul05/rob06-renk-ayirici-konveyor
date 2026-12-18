"""
ROB-06 Konveyör Renk Ayırıcı - Kamera Tabanlı HSV Renk Eşikleme ve Görü Modülü
BM 331 Görüntü İşleme prensiplerine uygun HSV eşikleme, kontur analizi ve gürültü filtreleme.
"""

import cv2
import numpy as np
from typing import Dict, Tuple, Optional, List, Any


class HSVThresholdConfig:
    """HSV renk uzayı eşik değerleri yapılandırması."""

    # OpenCV HSV Aralığı: H: 0-180, S: 0-255, V: 0-255
    # Kırmızı renk H ekseninde 0 ve 180 çevresinde iki bölgeye ayrılır.
    RED_LOWER_1 = np.array([0, 100, 70], dtype=np.uint8)
    RED_UPPER_1 = np.array([10, 255, 255], dtype=np.uint8)
    RED_LOWER_2 = np.array([170, 100, 70], dtype=np.uint8)
    RED_UPPER_2 = np.array([180, 255, 255], dtype=np.uint8)

    # Yeşil renk aralığı
    GREEN_LOWER = np.array([35, 80, 60], dtype=np.uint8)
    GREEN_UPPER = np.array([85, 255, 255], dtype=np.uint8)

    # Mavi renk aralığı
    BLUE_LOWER = np.array([90, 80, 60], dtype=np.uint8)
    BLUE_UPPER = np.array([135, 255, 255], dtype=np.uint8)

    # Minimum parça alanı (piksel kare) - gürültüleri elemek için
    MIN_CONTOUR_AREA = 800

    # Kutu eşleşmeleri
    BIN_MAPPING = {
        "RED": 1,
        "GREEN": 2,
        "BLUE": 3,
        "UNKNOWN": 0
    }


class ColorClassifier:
    """HSV uzayında renk tespiti ve bölütleme yapan sınıflandırıcı."""

    def __init__(self, config: Optional[HSVThresholdConfig] = None):
        self.config = config or HSVThresholdConfig()
        # Morfolojik işlemler için kernel (5x5 eliptik)
        self.morph_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    def preprocess_frame(self, frame: np.ndarray, blur_ksize: int = 5) -> np.ndarray:
        """Gürültüyü azaltmak için Gauss bulanıklaştırma uygular ve HSV'ye dönüştürür."""
        blurred = cv2.GaussianBlur(frame, (blur_ksize, blur_ksize), 0)
        hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)
        return hsv

    def get_color_masks(self, hsv_frame: np.ndarray) -> Dict[str, np.ndarray]:
        """Her renk sınıfı için ikili (binary) maskeleri üretir ve morfolojik temizlik uygular."""
        # Kırmızı için çift aralık birleşimi
        mask_red1 = cv2.inRange(hsv_frame, self.config.RED_LOWER_1, self.config.RED_UPPER_1)
        mask_red2 = cv2.inRange(hsv_frame, self.config.RED_LOWER_2, self.config.RED_UPPER_2)
        mask_red = cv2.bitwise_or(mask_red1, mask_red2)

        # Yeşil maskesi
        mask_green = cv2.inRange(hsv_frame, self.config.GREEN_LOWER, self.config.GREEN_UPPER)

        # Mavi maskesi
        mask_blue = cv2.inRange(hsv_frame, self.config.BLUE_LOWER, self.config.BLUE_UPPER)

        # Morfolojik Açma (Opening: Erozyon + Genişleme) -> Küçük beyaz noktacıkları siler
        # Morfolojik Kapama (Closing: Genişleme + Erozyon) -> Parça içindeki delikleri kapatır
        clean_masks = {}
        for color, mask in [("RED", mask_red), ("GREEN", mask_green), ("BLUE", mask_blue)]:
            opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.morph_kernel, iterations=1)
            closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, self.morph_kernel, iterations=2)
            clean_masks[color] = closed

        return clean_masks

    def classify_region_or_frame(self, frame: np.ndarray, roi: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """
        Verilen karede veya ilgi bölgesinde (ROI) en belirgin rengi tespit eder.
        ROI formatı: (x, y, w, h)
        """
        target = frame
        if roi:
            x, y, w, h = roi
            target = frame[y:y+h, x:x+w]

        if target.size == 0:
            return {
                "color": "UNKNOWN",
                "target_bin": 0,
                "confidence": 0.0,
                "area": 0,
                "bbox": None,
                "hsv_mean": (0.0, 0.0, 0.0)
            }

        hsv = self.preprocess_frame(target)
        masks = self.get_color_masks(hsv)

        best_color = "UNKNOWN"
        max_area = 0
        best_contour = None
        best_bbox = None

        for color_name, mask in masks.items():
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > self.config.MIN_CONTOUR_AREA and area > max_area:
                    max_area = area
                    best_color = color_name
                    best_contour = cnt
                    bx, by, bw, bh = cv2.boundingRect(cnt)
                    if roi:
                        best_bbox = (bx + roi[0], by + roi[1], bw, bh)
                    else:
                        best_bbox = (bx, by, bw, bh)

        # Ortalama HSV değerlerini hesapla
        if best_color != "UNKNOWN" and best_contour is not None:
            mask = masks[best_color]
            mean_val = cv2.mean(hsv, mask=mask)[:3]
            # Güven skoru: Parça alanının ROI alanına oranı (maksimum 1.0)
            total_target_area = target.shape[0] * target.shape[1]
            confidence = min(round(float(max_area / (total_target_area * 0.5)), 2), 1.0) if total_target_area > 0 else 0.95
            confidence = max(confidence, 0.85)
        else:
            mean_val = cv2.mean(hsv)[:3]
            confidence = 0.0

        return {
            "color": best_color,
            "target_bin": self.config.BIN_MAPPING.get(best_color, 0),
            "confidence": confidence,
            "area": int(max_area),
            "bbox": best_bbox,
            "hsv_mean": (round(mean_val[0], 2), round(mean_val[1], 2), round(mean_val[2], 2))
        }


class SyntheticConveyorGenerator:
    """
    Donanım gelene kadar masada veya bantta video çekimi simülasyonu sağlayan sentetik kare ve video üreteci.
    Normal, Loş ve Parlak aydınlatma modlarını, bant gürültüsünü ve parça geçişini destekler.
    """

    COLOR_BGR_MAP = {
        "RED": (30, 30, 220),
        "GREEN": (40, 210, 40),
        "BLUE": (220, 60, 30)
    }

    def __init__(self, width: int = 640, height: int = 360, belt_color: Tuple[int, int, int] = (60, 60, 60)):
        self.width = width
        self.height = height
        self.belt_color = belt_color

    def create_frame(self, piece_color: Optional[str] = None, piece_x: int = 320,
                     lighting: str = "NORMAL") -> np.ndarray:
        """Belirtilen renk, konum ve aydınlatma koşulunda sentetik kare üretir."""
        # 1. Taban mat gri konveyör bandı
        frame = np.full((self.height, self.width, 3), self.belt_color, dtype=np.uint8)

        # Konveyör bandı kılavuz çizgileri
        cv2.line(frame, (0, 80), (self.width, 80), (45, 45, 45), 2)
        cv2.line(frame, (0, self.height - 80), (self.width, self.height - 80), (45, 45, 45), 2)

        # 2. Parça çizimi
        if piece_color in self.COLOR_BGR_MAP:
            bgr = self.COLOR_BGR_MAP[piece_color]
            # 60x60 ebadında kare blok
            top_left = (piece_x - 30, self.height // 2 - 30)
            bottom_right = (piece_x + 30, self.height // 2 + 30)
            cv2.rectangle(frame, top_left, bottom_right, bgr, -1)
            # Hafif iç gölge ve köşe yumuşatma efekti
            cv2.rectangle(frame, top_left, bottom_right, (max(0, bgr[0]-30), max(0, bgr[1]-30), max(0, bgr[2]-30)), 2)

        # 3. Aydınlatma Koşulu Simülasyonu
        if lighting == "DIM":
            # Işığı %40 kıs
            frame = (frame * 0.6).astype(np.uint8)
        elif lighting == "BRIGHT":
            # Parlak spot ışık ve hafif beyaz doygunluğu
            brightened = cv2.add(frame, np.full(frame.shape, 45, dtype=np.uint8))
            frame = brightened

        # 4. Sensör ve kamera gürültüsü (Gaussian Noise)
        noise = np.random.normal(0, 3, frame.shape).astype(np.int16)
        noisy_frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        return noisy_frame

    def generate_test_video(self, output_path: str, piece_sequence: List[str],
                            fps: int = 30, lighting: str = "NORMAL") -> None:
        """Parçaların bant üzerinden sırayla geçtiği MP4 test videosu üretir."""
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (self.width, self.height))

        # Her parça bantta soldan sağa hareket eder (0 -> width)
        for color in piece_sequence:
            for x in range(-40, self.width + 50, 15):
                frame = self.create_frame(piece_color=color, piece_x=x, lighting=lighting)
                out.write(frame)
            # Parçalar arası boşluk (10 boş kare)
            for _ in range(10):
                frame = self.create_frame(piece_color=None, lighting=lighting)
                out.write(frame)

        out.release()
