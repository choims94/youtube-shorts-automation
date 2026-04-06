"""
효과 선택기 — 장면 유형에 따른 적절한 전환 효과 매핑
"""

import logging
from enum import Enum
from typing import Dict, Any


class EffectType(Enum):
    """영상 효과 유형"""
    KEN_BURNS = "ken_burns"     # 줌인/줌아웃/팬 (긴장/일반)
    SLIDESHOW = "slideshow"     # 단순 페이드 전환 (정보)
    MOSAIC = "mosaic"           # 다중 이미지 조합 (클라이맥스)


class EffectSelector:
    """장면 유형 → 효과 매핑"""

    TYPE_MAP = {
        "tension": EffectType.KEN_BURNS,
        "info": EffectType.SLIDESHOW,
        "climax": EffectType.MOSAIC,
        "neutral": EffectType.KEN_BURNS,
    }

    # 효과별 파라미터 기본값
    EFFECT_PARAMS: Dict[EffectType, Dict[str, Any]] = {
        EffectType.KEN_BURNS: {
            "zoom_duration": 3.0,
            "zoom_intensity": 0.15,
            "easing": "ease_in_out",
        },
        EffectType.SLIDESHOW: {
            "fade_duration": 0.5,
            "display_duration": 3.0,
        },
        EffectType.MOSAIC: {
            "max_images": 3,
            "layout": "stacked",
            "transition_speed": 1.0,
        },
    }

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)

    def select(self, segment_type: str) -> EffectType:
        """장면 유형 → 효과 유형 선택"""
        effect = self.TYPE_MAP.get(segment_type, EffectType.KEN_BURNS)
        self.logger.debug(f"효과 선택: {segment_type} → {effect.value}")
        return effect

    def get_params(self, effect_type: EffectType) -> Dict[str, Any]:
        """효과 유형 → 적용 파라미터"""
        return self.EFFECT_PARAMS.get(effect_type, self.EFFECT_PARAMS[EffectType.KEN_BURNS])
