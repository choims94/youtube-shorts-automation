"""
VisualPlanner 모듈 단위 테스트
"""

import pytest
from video_production.visual_planner import VisualPlanner, SegmentType


def test_planner_initialization():
    planner = VisualPlanner()
    assert planner is not None


def test_planner_identifies_tension_segments():
    """급락/폭락/공포 문구 → tension 타입"""
    planner = VisualPlanner()
    segments = planner.analyze_script("비트코인이 20% 급락하며 시장이 공포에 휩싸였습니다")
    assert len(segments) > 0
    assert any(s.segment_type == SegmentType.TENSION for s in segments)


def test_planner_identifies_info_segments():
    """기술 설명 문구 → info 타입"""
    planner = VisualPlanner()
    segments = planner.analyze_script("RSI 지표는 상대강도지수로, 모멘텀을 측정하는 기술적 지표입니다")
    assert len(segments) > 0
    assert any(s.segment_type == SegmentType.INFO for s in segments)


def test_planner_identifies_climax_segments():
    """결론/핵심 문구 → climax 타입"""
    planner = VisualPlanner()
    segments = planner.analyze_script("결론적으로 이 알고리즘의 핵심은 바로 이 부분입니다")
    assert len(segments) > 0
    assert any(s.segment_type == SegmentType.CLIMAX for s in segments)


def test_planner_generates_flux_prompts():
    """각 세그먼트에 Flux 프롬프트 포함"""
    planner = VisualPlanner()
    segments = planner.analyze_script("비트코인이 폭등했습니다")
    for seg in segments:
        assert seg.flux_prompt is not None
        assert len(seg.flux_prompt) > 10


def test_manifest_json_structure():
    """visual_manifest.json 형식 출력"""
    planner = VisualPlanner()
    manifest = planner.create_manifest("비트코인이 20% 급락했습니다")
    assert "segments" in manifest
    assert isinstance(manifest["segments"], list)
    assert len(manifest["segments"]) > 0
