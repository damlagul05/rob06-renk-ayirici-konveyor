"""
ROB-06 Konveyör Renk Ayırıcı - Karışıklık Matrisi (Confusion Matrix) ve Başarım Değerlendirici
BM 221 Olasılık ve İstatistik standartlarına uygun 150 parçalık (50K, 50Y, 50M) doğrulama protokolü.
"""

import numpy as np
from typing import Dict, List, Tuple, Any
import matplotlib.pyplot as plt


class ConfusionMatrixEvaluator:
    """Sınıflandırma başarımını, karışıklık matrisini ve metrikleri hesaplayan sınıf."""

    CLASSES = ["RED", "GREEN", "BLUE"]

    def __init__(self, classes: List[str] = None):
        self.classes = classes or self.CLASSES
        self.class_to_idx = {c: i for i, c in enumerate(self.classes)}
        self.num_classes = len(self.classes)
        # matrix[actual, predicted]
        self.matrix = np.zeros((self.num_classes, self.num_classes), dtype=int)
        self.unclassified_count = 0

    def add_prediction(self, actual: str, predicted: str) -> None:
        """Tek bir tahmin sonucunu matrise işler."""
        if actual not in self.class_to_idx:
            raise ValueError(f"Bilinmeyen gerçek sınıf: {actual}")

        act_idx = self.class_to_idx[actual]
        if predicted in self.class_to_idx:
            pred_idx = self.class_to_idx[predicted]
            self.matrix[act_idx, pred_idx] += 1
        else:
            self.unclassified_count += 1

    def compute_metrics(self) -> Dict[str, Any]:
        """Genel doğruluk, karışma oranı ve sınıf başına Hassasiyet / Duyarlılık metriklerini hesaplar."""
        total_samples = int(np.sum(self.matrix)) + self.unclassified_count
        correct_samples = int(np.trace(self.matrix))
        overall_accuracy = (correct_samples / total_samples) if total_samples > 0 else 0.0
        confusion_rate = 1.0 - overall_accuracy

        per_class_metrics = {}
        for i, class_name in enumerate(self.classes):
            tp = int(self.matrix[i, i])
            fn = int(np.sum(self.matrix[i, :])) - tp
            fp = int(np.sum(self.matrix[:, i])) - tp

            precision = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
            recall = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

            per_class_metrics[class_name] = {
                "support": int(np.sum(self.matrix[i, :])),
                "true_positives": tp,
                "false_positives": fp,
                "false_negatives": fn,
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "f1_score": round(f1, 4)
            }

        return {
            "total_samples": total_samples,
            "correct_samples": correct_samples,
            "overall_accuracy": round(overall_accuracy, 4),
            "overall_accuracy_pct": round(overall_accuracy * 100.0, 2),
            "confusion_rate_pct": round(confusion_rate * 100.0, 2),
            "unclassified_count": self.unclassified_count,
            "matrix": self.matrix.tolist(),
            "classes": self.classes,
            "per_class": per_class_metrics
        }

    def generate_protocol_sequence(self, count_per_color: int = 50, seed: int = 42) -> List[str]:
        """
        Şartnamede istenen planlı test sırasını üretir:
        50 Kırmızı, 50 Yeşil, 50 Mavi parçayı deterministik ve dengeli karıştırır.
        """
        rng = np.random.default_rng(seed)
        sequence = ["RED"] * count_per_color + ["GREEN"] * count_per_color + ["BLUE"] * count_per_color
        rng.shuffle(sequence)
        return sequence

    def save_matrix_plot(self, output_path: str, title: str = "Karışıklık Matrisi") -> None:
        """Karışıklık matrisini ısı haritası (heatmap) olarak PNG formatında kaydeder."""
        fig, ax = plt.subplots(figsize=(5, 4), dpi=150)
        im = ax.imshow(self.matrix, interpolation='nearest', cmap=plt.cm.Blues)
        ax.figure.colorbar(im, ax=ax)

        ax.set(xticks=np.arange(self.num_classes),
               yticks=np.arange(self.num_classes),
               xticklabels=self.classes, yticklabels=self.classes,
               title=title,
               ylabel='Gerçek Renk (Ground Truth)',
               xlabel='Tespit Edilen Renk (Predicted)')

        # Değerleri kutuların içine yaz
        thresh = self.matrix.max() / 2.
        for i in range(self.num_classes):
            for j in range(self.num_classes):
                ax.text(j, i, format(self.matrix[i, j], 'd'),
                        ha="center", va="center",
                        color="white" if self.matrix[i, j] > thresh else "black",
                        fontweight="bold")

        fig.tight_layout()
        fig.savefig(output_path)
        plt.close(fig)
