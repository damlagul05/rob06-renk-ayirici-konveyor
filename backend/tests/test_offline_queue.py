"""
Birim Testleri: Mock ESP32 Çevrimdışı Kuyruk ve 30 Saniye Ağ Kesinti Testi (pytest)
Şartname Ölçütü: "MQTT bağlantısı 30 saniye kesildiğinde hiçbir olay kaybolmaz;
kesinti sonrası kuyruk boşalır ve veri tabanındaki sayım tutar."
"""

import pytest
from src.mock_esp32_conveyor import MockESP32Conveyor


def test_offline_queue_buffering_and_flush():
    mock_esp32 = MockESP32Conveyor(shift_id="TEST_OUTAGE_01")
    dispatched_events = []
    mock_esp32.mqtt_publisher = lambda topic, payload, qos: dispatched_events.append(payload)

    # 1. Normal akışta 10 parça (ağ bağlı)
    for _ in range(10):
        mock_esp32.process_piece_passage(actual_color="RED")

    assert len(dispatched_events) == 10
    assert len(mock_esp32.offline_queue) == 0

    # 2. 30 Saniyelik Ağ Kesintisi Simülasyonu (25 parça geçişi)
    mock_esp32.set_network_state(connected=False)
    for _ in range(25):
        mock_esp32.process_piece_passage(actual_color="GREEN")

    # Kesinti sırasında sunucuya giden mesaj sayısı artmamalı, kuyrukta birikmeli
    assert len(dispatched_events) == 10
    assert len(mock_esp32.offline_queue) == 25

    # 3. Ağ Yeniden Geldiğinde Kuyruğun Boşaltılması (Flush)
    mock_esp32.set_network_state(connected=True)

    assert len(mock_esp32.offline_queue) == 0
    assert len(dispatched_events) == 35  # 10 + 25 = 35 (Sıfır veri kaybı)


def test_queue_capacity_limit():
    mock_esp32 = MockESP32Conveyor(shift_id="TEST_OUTAGE_02")
    mock_esp32.set_network_state(connected=False)

    # Maksimum kapasiteden fazla (220 adet) parça geçişi
    for _ in range(220):
        mock_esp32.process_piece_passage(actual_color="BLUE")

    # FIFO dairesel bellek sınırı 200 olmalıdır
    assert len(mock_esp32.offline_queue) == 200
