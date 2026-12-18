"""
ROB-06 Konveyör Renk Ayırıcı - Zamanlama Bütçesi ve Gecikme Hesaplama Modülü
Bant hızı, mesafe, servo hareket süresi ve kamera RTT gecikmesinin analitik formülasyonu.
"""

from dataclasses import dataclass
from typing import Dict, List, Any


@dataclass
class TimingParameters:
    """Konveyör hattı fiziksel ve elektriksel zamanlama parametreleri."""
    belt_speed_cm_s: float          # Bant lineer hızı (cm/sn), tipik: 8.0 - 15.0 cm/sn
    distance_cm: float              # Okuma noktası ile ayırıcı servo dil arası mesafe (cm), tipik: 15.0 - 25.0 cm
    servo_reaction_time_ms: float   # Servonun 0 dereceden ayırma açısına (35 derece) ulaşma süresi (ms), tipik: 150 - 250 ms
    camera_rtt_ms: float = 0.0      # Kamera modu için ağ gidiş-dönüş ve görü işleme süresi (ms), tipik: 80 - 150 ms (TCS modunda 0)
    piece_length_cm: float = 4.0    # Parçanın fiziksel uzunluğu (cm) - tolerans penceresi hesabı için


class TimingBudgetCalculator:
    """Zamanlama bütçesini kuran, tetikleme gecikmesini hesaplayan ve tolerans analizi yapan sınıf."""

    def __init__(self, params: TimingParameters):
        self.params = params

    def calculate_transit_time_ms(self) -> float:
        """Parçanın okuma noktasından ayırıcı dil eksenine varış süresi (ms)."""
        if self.params.belt_speed_cm_s <= 0:
            raise ValueError("Bant hızı sıfırdan büyük olmalıdır.")
        # t = (d / v) * 1000
        return (self.params.distance_cm / self.params.belt_speed_cm_s) * 1000.0

    def calculate_trigger_delay_ms(self, method: str = "TCS34725") -> float:
        """
        Sensör tetiklemesinden sonra servoya hareket komutu verilene kadar beklenecek net gecikme (ms).
        Formül:
            TCS34725: Gecikme = Transit_Süresi - Servo_Tepki_Süresi
            Kamera:   Gecikme = Transit_Süresi - Servo_Tepki_Süresi - Kamera_RTT
        """
        transit_ms = self.calculate_transit_time_ms()
        rtt = self.params.camera_rtt_ms if method.upper() == "CAMERA" else 0.0

        delay_ms = transit_ms - self.params.servo_reaction_time_ms - rtt
        return max(0.0, delay_ms)

    def calculate_acceptance_window_ms(self) -> float:
        """
        Parçanın dil önünden geçerken başarıyla yakalanabileceği zaman penceresi toleransı (ms).
        Tolerans = (Parça Uzunluğu / Bant Hızı) * 1000
        """
        return (self.params.piece_length_cm / self.params.belt_speed_cm_s) * 1000.0

    def get_budget_report(self) -> Dict[str, Any]:
        """Tüm zamanlama bütçesini detaylı rapor olarak döndürür."""
        transit_ms = self.calculate_transit_time_ms()
        tcs_delay = self.calculate_trigger_delay_ms("TCS34725")
        cam_delay = self.calculate_trigger_delay_ms("CAMERA")
        window_ms = self.calculate_acceptance_window_ms()

        return {
            "belt_speed_cm_s": self.params.belt_speed_cm_s,
            "distance_cm": self.params.distance_cm,
            "transit_time_ms": round(transit_ms, 2),
            "servo_reaction_time_ms": self.params.servo_reaction_time_ms,
            "camera_rtt_ms": self.params.camera_rtt_ms,
            "tcs_trigger_delay_ms": round(tcs_delay, 2),
            "camera_trigger_delay_ms": round(cam_delay, 2),
            "acceptance_window_ms": round(window_ms, 2),
            "tolerance_margin_ms": round(window_ms / 2.0, 2)
        }

    def simulate_delay_sweep(self, offsets_ms: List[int] = None, method: str = "CAMERA") -> List[Dict[str, Any]]:
        """
        Şartnamedeki gecikme taraması simülasyonu:
        [-100, -50, 0, +50, +100] ms ofsetler vererek teorik yakalama oranını (doğru kutu oranı) modeller.
        """
        if offsets_ms is None:
            offsets_ms = [-100, -50, 0, 50, 100]

        optimal_delay = self.calculate_trigger_delay_ms(method)
        half_window = self.calculate_acceptance_window_ms() / 2.0

        sweep_results = []
        for offset in offsets_ms:
            tested_delay = optimal_delay + offset
            # Hata miktarı: |tested_delay - optimal_delay|
            error = abs(offset)
            if error <= (half_window * 0.4):
                rate = 1.0 - (error / (half_window * 2.0))
            elif error <= half_window:
                rate = 0.85 - ((error - half_window * 0.4) / half_window)
            else:
                # Pencere dışına çıktıkça yakalama oranı hızla düşer
                overshoot = error - half_window
                rate = max(0.05, 0.40 - (overshoot / 100.0))

            sweep_results.append({
                "offset_ms": offset,
                "tested_delay_ms": round(tested_delay, 1),
                "sorting_accuracy_pct": round(rate * 100.0, 1),
                "is_optimal": offset == 0
            })

        return sweep_results
