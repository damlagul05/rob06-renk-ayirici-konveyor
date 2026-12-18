"""
Birim Testleri: Veri Tabanı Şeması ve Toplulaştırma Sorguları (pytest)
"""

import pytest
import os
from datetime import datetime, timedelta
from src.database import DatabaseManager


@pytest.fixture
def db(tmp_path):
    db_file = str(tmp_path / "test_conveyor.db")
    return DatabaseManager(db_path=db_file)


def test_shift_and_piece_records(db):
    shift_id = "TEST_SHIFT_01"
    db.start_shift(shift_id=shift_id, operator_name="Test Operator", method="CAMERA")

    # 1 doğru kırmızı, 1 hatalı yeşil (aslında kırmızı)
    db.record_piece(
        shift_id=shift_id, sequence_no=1, method="CAMERA",
        detected_color="RED", target_bin=1, actual_color="RED",
        raw_hsv=(175.0, 200.0, 180.0), processing_time_ms=30.0
    )
    db.record_piece(
        shift_id=shift_id, sequence_no=2, method="CAMERA",
        detected_color="GREEN", target_bin=2, actual_color="RED",  # Karışan parça
        raw_hsv=(50.0, 190.0, 170.0), processing_time_ms=32.0
    )

    summary = db.get_shift_summary(shift_id)
    assert summary["total_processed"] == 2
    assert summary["total_misclassified"] == 1
    assert summary["accuracy_pct"] == 50.0


def test_color_distribution(db):
    shift_id = "TEST_SHIFT_02"
    db.start_shift(shift_id=shift_id, operator_name="Test Operator", method="TCS34725")

    for i in range(3):
        db.record_piece(shift_id=shift_id, sequence_no=i+1, method="TCS34725",
                        detected_color="BLUE", target_bin=3, actual_color="BLUE")

    dist = db.get_color_distribution(shift_id)
    assert len(dist) == 1
    assert dist[0]["detected_color"] == "BLUE"
    assert dist[0]["piece_count"] == 3
    assert dist[0]["ratio_pct"] == 100.0


def test_downtime_summary(db):
    shift_id = "TEST_SHIFT_03"
    db.start_shift(shift_id=shift_id, operator_name="Test Operator")

    t1 = datetime.now()
    t2 = t1 + timedelta(seconds=45)
    db.record_downtime(shift_id, t1, t2, reason="OPERATOR_PAUSE")

    dt_summary = db.get_downtime_summary(shift_id)
    assert dt_summary["stop_count"] == 1
    assert dt_summary["total_downtime_sec"] == 45.0
