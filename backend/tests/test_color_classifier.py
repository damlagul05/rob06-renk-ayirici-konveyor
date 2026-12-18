"""
Birim Testleri: HSV Renk Sınıflandırma ve Bölütleme (pytest)
"""

import pytest
import numpy as np
from src.color_classifier import ColorClassifier, SyntheticConveyorGenerator, HSVThresholdConfig


@pytest.fixture
def classifier():
    return ColorClassifier()


@pytest.fixture
def generator():
    return SyntheticConveyorGenerator()


def test_classify_red_piece(classifier, generator):
    frame = generator.create_frame(piece_color="RED", piece_x=320, lighting="NORMAL")
    res = classifier.classify_region_or_frame(frame)
    assert res["color"] == "RED"
    assert res["target_bin"] == 1
    assert res["confidence"] >= 0.8
    assert res["area"] > HSVThresholdConfig.MIN_CONTOUR_AREA


def test_classify_green_piece(classifier, generator):
    frame = generator.create_frame(piece_color="GREEN", piece_x=320, lighting="NORMAL")
    res = classifier.classify_region_or_frame(frame)
    assert res["color"] == "GREEN"
    assert res["target_bin"] == 2
    assert res["confidence"] >= 0.8


def test_classify_blue_piece(classifier, generator):
    frame = generator.create_frame(piece_color="BLUE", piece_x=320, lighting="NORMAL")
    res = classifier.classify_region_or_frame(frame)
    assert res["color"] == "BLUE"
    assert res["target_bin"] == 3
    assert res["confidence"] >= 0.8


def test_empty_belt_returns_unknown(classifier, generator):
    frame = generator.create_frame(piece_color=None, lighting="NORMAL")
    res = classifier.classify_region_or_frame(frame)
    assert res["color"] == "UNKNOWN"
    assert res["target_bin"] == 0
    assert res["confidence"] == 0.0


def test_lighting_variations(classifier, generator):
    for lighting in ["DIM", "BRIGHT"]:
        for color in ["RED", "GREEN", "BLUE"]:
            frame = generator.create_frame(piece_color=color, piece_x=320, lighting=lighting)
            res = classifier.classify_region_or_frame(frame)
            assert res["color"] == color, f"{lighting} ışık altında {color} rengi tespit edilemedi!"
