"""
ROB-06 Konveyör Renk Ayırıcı - Yer Toplayıcı Servisi (Collector Service)
BM 302 Bilgisayar Ağları ilkelerine uygun MQTT abonesi ve SQLite veritabanı yazıcısı.
"""

import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any
import paho.mqtt.client as mqtt

from .database import DatabaseManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')


class CollectorService:
    """MQTT olaylarını dinleyip SQLite veritabanına kaydeden toplayıcı servis."""

    TOPIC_PIECE_EVENT = "conveyor/rob06/event/piece_sorted"
    TOPIC_DOWNTIME = "conveyor/rob06/system/downtime"
    TOPIC_HEARTBEAT = "conveyor/rob06/telemetry/heartbeat"

    def __init__(self, db_manager: DatabaseManager, broker_host: str = "localhost", broker_port: int = 1883):
        self.db = db_manager
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.client: Optional[mqtt.Client] = None
        self.is_running = False
        self.processed_event_count = 0

    def handle_piece_sorted_payload(self, data: Dict[str, Any]) -> None:
        """Gelen parça olayı JSON sözlüğünü veritabanına yazar."""
        shift_id = data.get("shift_id", "DEFAULT_SHIFT")
        seq_no = data.get("sequence_no", 0)
        method = data.get("method", "CAMERA")
        det_color = data.get("detected_color", "UNKNOWN")
        target_bin = data.get("target_bin", 0)
        actual_color = data.get("actual_color")

        raw_hsv = data.get("raw_hsv")
        raw_tcs = data.get("raw_tcs")

        calc_delay = data.get("delay_calculated_ms", 0.0)
        act_delay = data.get("actual_delay_ms", 0.0)
        proc_time = data.get("processing_time_ms", 0.0)
        status = data.get("sorting_status", "SORTED")

        ts_val = data.get("timestamp")
        detection_dt = datetime.fromtimestamp(ts_val) if ts_val else datetime.now()

        self.db.record_piece(
            shift_id=shift_id,
            sequence_no=seq_no,
            method=method,
            detected_color=det_color,
            target_bin=target_bin,
            actual_color=actual_color,
            raw_hsv=tuple(raw_hsv) if raw_hsv else None,
            raw_tcs=tuple(raw_tcs) if raw_tcs else None,
            calculated_delay_ms=calc_delay,
            actual_delay_ms=act_delay,
            processing_time_ms=proc_time,
            sorting_status=status,
            detection_timestamp=detection_dt
        )
        self.processed_event_count += 1
        logging.info(f"Parça kaydedildi: Shift={shift_id}, Sıra={seq_no}, Renk={det_color}, Kutu={target_bin}")

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logging.info(f"MQTT Broker'a bağlanıldı: {self.broker_host}:{self.broker_port}")
            # QoS 1 ile konulara abone ol
            client.subscribe([(self.TOPIC_PIECE_EVENT, 1),
                              (self.TOPIC_DOWNTIME, 1),
                              (self.TOPIC_HEARTBEAT, 0)])
        else:
            logging.error(f"MQTT Bağlantı hatası: Dönüş kodu = {rc}")

    def on_message(self, client, userdata, msg):
        try:
            payload_str = msg.payload.decode('utf-8')
            data = json.loads(payload_str)

            if msg.topic == self.TOPIC_PIECE_EVENT:
                self.handle_piece_sorted_payload(data)
            elif msg.topic == self.TOPIC_DOWNTIME:
                # Duruş kaydı
                shift_id = data.get("shift_id")
                reason = data.get("reason", "UNKNOWN_DOWNTIME")
                logging.info(f"Duruş sinyali alındı: {shift_id} - {reason}")
        except Exception as e:
            logging.error(f"Mesaj işleme hatası: {e}")

    def start_listening(self) -> None:
        """Mosquitto broker dinleyicisini başlatır."""
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()
            self.is_running = True
        except Exception as e:
            logging.warning(f"MQTT Broker'a bağlanılamadı ({self.broker_host}:{self.broker_port}): {e}. Yerel simülasyon modunda çalışabilirsiniz.")
            self.is_running = False

    def stop_listening(self) -> None:
        if self.client and self.is_running:
            self.client.loop_stop()
            self.client.disconnect()
            self.is_running = False
