"""
Birim Testleri: Zamanlama Bütçesi ve Gecikme Hesaplaması (pytest)
"""

import pytest
from src.timing_budget import TimingParameters, TimingBudgetCalculator


def test_transit_time_calculation():
    params = TimingParameters(
        belt_speed_cm_s=10.0,
        distance_cm=20.0,
        servo_reaction_time_ms=200.0,
        camera_rtt_ms=100.0
    )
    calc = TimingBudgetCalculator(params)
    # Transit süresi: (20 cm / 10 cm/s) * 1000 = 2000 ms
    assert calc.calculate_transit_time_ms() == 2000.0


def test_trigger_delay_calculation():
    params = TimingParameters(
        belt_speed_cm_s=10.0,
        distance_cm=20.0,
        servo_reaction_time_ms=200.0,
        camera_rtt_ms=100.0
    )
    calc = TimingBudgetCalculator(params)
    # TCS modu: 2000 - 200 = 1800 ms
    assert calc.calculate_trigger_delay_ms("TCS34725") == 1800.0
    # Kamera modu: 2000 - 200 - 100 = 1700 ms
    assert calc.calculate_trigger_delay_ms("CAMERA") == 1700.0


def test_acceptance_window():
    params = TimingParameters(
        belt_speed_cm_s=10.0,
        distance_cm=20.0,
        servo_reaction_time_ms=200.0,
        piece_length_cm=4.0
    )
    calc = TimingBudgetCalculator(params)
    # Tolerans penceresi: (4 cm / 10 cm/s) * 1000 = 400 ms (±200 ms tolerans marjı)
    assert calc.calculate_acceptance_window_ms() == 400.0


def test_invalid_speed_raises_error():
    params = TimingParameters(
        belt_speed_cm_s=0.0,
        distance_cm=20.0,
        servo_reaction_time_ms=200.0
    )
    calc = TimingBudgetCalculator(params)
    with pytest.raises(ValueError):
        calc.calculate_transit_time_ms()
