"""
ROB-06 Konveyör Renk Ayırıcı - Mock ESP32 ve Konveyör Simülatörü
Donanım gelmeden önce MQTT akışını, 200 öğelik çevrimdışı dairesel bellek kuyruğunu
ve 30 saniyelik ağ kesinti senaryosunu donanımsız test etmek için yazılmıştır.
"""

import time
import json
from collections import deque
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass, asdict


@dataclass
class PieceEvent:
    shift_id: str
    sequence_no: int
    method: str
    detected_color: str
    target_bin: int
    actual_color: str
    raw_hsv: Optional[tuple]
    raw_tcs: Optional[tuple]
    delay_calculated_ms: float
    actual_delay_ms: float
    processing_time_ms: float
    sorting_status: str
    timestamp: float


class MockESP32Conveyor:
    """
    ESP32 gömülü yazılımını ve mini konveyör bandını simüle eden sınıf.
    - Donanımsal IR kesme algılayıcı tetiği
    - Servonun fiziksel yönlendirme gecikmesi
    - 200 öğe kapasiteli çevrimdışı halka kuyruk (offline ring buffer)
    - Ağ bağlantısı koparma ve geri bağlanma simülasyonu
    """

    MAX_OFFLINE_QUEUE_CAPACITY = 200

    def __init__(self, shift_id: str = "SHIFT_DEMO_01", method: str = "CAMERA"):
        self.shift_id = shift_id
        self.method = method
        self.sequence_counter = 0
        self.is_connected_to_broker = True
        self.offline_queue: deque = deque(maxlen=self.MAX_OFFLINE_QUEUE_CAPACITY)
        self.published_events: List[Dict[str, Any]] = []

        # İsteğe bağlı harici MQTT yayın fonksiyonu: fn(topic, payload, qos)
        self.mqtt_publisher: Optional[Callable[[str, str, int], None]] = None

    def set_network_state(self, connected: bool) -> None:
        """Ağ bağlantısını keser veya yeniden bağlar."""
        self.is_connected_to_broker = connected
        if connected and len(self.offline_queue) > 0:
            self._flush_offline_queue()

    def process_piece_passage(self, actual_color: str,
                              detected_color: Optional[str] = None,
                              target_bin: Optional[int] = None,
                              raw_hsv: Optional[tuple] = None,
                              raw_tcs: Optional[tuple] = None,
                              delay_ms: float = 680.0,
                              processing_time_ms: float = 35.0) -> PieceEvent:
        """
        Banttan geçen bir parçanın algılama ve ayırma döngüsünü yürütür.
        """
        self.sequence_counter += 1
        det_color = detected_color or actual_color

        if target_bin is None:
            bin_map = {"RED": 1, "GREEN": 2, "BLUE": 3}
            t_bin = bin_map.get(det_color, 0)
        else:
            t_bin = target_bin

        event = PieceEvent(
            shift_id=self.shift_id,
            sequence_no=self.sequence_counter,
            method=self.method,
            detected_color=det_color,
            target_bin=t_bin,
            actual_color=actual_color,
            raw_hsv=raw_hsv,
            raw_tcs=raw_tcs,
            delay_calculated_ms=delay_ms,
            actual_delay_ms=delay_ms + 2.0,  # Küçük donanım sapması
            processing_time_ms=processing_time_ms,
            sorting_status="SORTED" if t_bin > 0 else "MISSED",
            timestamp=time.time()
        )

        event_dict = asdict(event)

        if self.is_connected_to_broker:
            self._dispatch_event(event_dict)
        else:
            # Bağlantı yokken yerel bellek tamponuna (offline queue) al
            self.offline_queue.append(event_dict)

        return event

    def _dispatch_event(self, event_dict: Dict[str, Any]) -> None:
        """Olayı MQTT üzerinden QoS 1 ile iletir."""
        self.published_events.append(event_dict)
        if self.mqtt_publisher:
            topic = "conveyor/rob06/event/piece_sorted"
            payload = json.dumps(event_dict)
            self.mqtt_publisher(topic, payload, 1)

    def _flush_offline_queue(self) -> int:
        """Bağlantı geri geldiğinde kuyruktaki birikmiş olayları sırayla yayınlar."""
        flushed_count = 0
        while self.offline_queue:
            queued_event = self.offline_queue.popleft()
            self._dispatch_event(queued_event)
            flushed_count += 1
        return flushed_count
