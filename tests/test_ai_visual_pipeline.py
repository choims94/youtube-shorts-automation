"""
AI 비주얼 파이프라인 통합 테스트
"""

import pytest
from video_production.visual_planner import VisualPlanner
from video_production.cost_tracker import CostTracker
from video_production.effect_selector import EffectSelector, EffectType


def test_full_pipeline_visual_planner_to_effects():
    """대본 → 장면분석 → 효과 매핑 전체 흐름"""
    script = (
        "비트코인이 20% 급락하며 시장이 공포에 휩싸였습니다. "
        "이때 RSI 지표는 25까지 떨어지며 과매도 구간을 알렸습니다. "
        "결론적으로 이 알고리즘의 핵심은 공포 속에서도 규칙을 지키는 것입니다."
    )

    planner = VisualPlanner()
    segments = planner.analyze_script(script)

    assert len(segments) >= 2

    selector = EffectSelector()
    effects = [selector.select(s.segment_type.value) for s in segments]

    # tension → ken_burns, info → slideshow, climax → mosaic
    assert EffectType.KEN_BURNS in effects
    assert EffectType.SLIDESHOW in effects
    assert EffectType.MOSAIC in effects


def test_cost_tracker_blocks_over_budget():
    """비용 초과 시 Fallback 동작"""
    tracker = CostTracker(max_cost=0.05, cost_per_image=0.04)
    
    # 1장 OK
    tracker.record_flux_image()
    assert tracker.is_within_budget
    
    # 2장 초과
    tracker.record_flux_image()
    assert not tracker.is_within_budget
    assert tracker.should_fallback


def test_manifest_json_structure():
    """visual_manifest.json 구조 검증"""
    planner = VisualPlanner()
    manifest = planner.create_manifest("비트코인 분석")
    
    assert "segments" in manifest
    assert "total_segments" in manifest
    for seg in manifest["segments"]:
        assert "text" in seg
        assert "type" in seg
        assert "flux_prompt" in seg
        assert "pexels_query" in seg
