"""
EffectSelector 모듈 단위 테스트
"""

import pytest
from video_production.effect_selector import EffectSelector, EffectType


def test_selector_initialization():
    selector = EffectSelector()
    assert selector is not None


def test_tension_selects_ken_burns():
    selector = EffectSelector()
    effect = selector.select("tension")
    assert effect == EffectType.KEN_BURNS


def test_info_selects_slideshow():
    selector = EffectSelector()
    effect = selector.select("info")
    assert effect == EffectType.SLIDESHOW


def test_climax_selects_mosaic():
    selector = EffectSelector()
    effect = selector.select("climax")
    assert effect == EffectType.MOSAIC


def test_neutral_selects_ken_burns():
    selector = EffectSelector()
    effect = selector.select("neutral")
    assert effect == EffectType.KEN_BURNS


def test_get_params_ken_burns():
    selector = EffectSelector()
    params = selector.get_params(EffectType.KEN_BURNS)
    assert "zoom_duration" in params
    assert params["zoom_intensity"] == 0.15


def test_get_params_slideshow():
    selector = EffectSelector()
    params = selector.get_params(EffectType.SLIDESHOW)
    assert "fade_duration" in params
    assert "display_duration" in params


def test_get_params_mosaic():
    selector = EffectSelector()
    params = selector.get_params(EffectType.MOSAIC)
    assert params["max_images"] == 3
    assert params["layout"] == "stacked"


def test_unknown_type_defaults_to_ken_burns():
    selector = EffectSelector()
    effect = selector.select("unknown_type_xyz")
    assert effect == EffectType.KEN_BURNS
