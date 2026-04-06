"""
CostTracker 모듈 단위 테스트
"""

import pytest
from video_production.cost_tracker import CostTracker


def test_cost_tracker_initialization():
    """기본 초기화 테스트"""
    tracker = CostTracker(max_cost=1.00, cost_per_image=0.04)
    assert tracker.total_cost == 0.0
    assert tracker.flux_count == 0
    assert tracker.free_count == 0
    assert tracker.is_within_budget is True


def test_cost_tracker_flux_tracking():
    """Flux AI 이미지 기록 테스트"""
    tracker = CostTracker(max_cost=1.00, cost_per_image=0.04)
    tracker.record_flux_image()
    assert tracker.flux_count == 1
    assert tracker.total_cost == pytest.approx(0.04)


def test_cost_tracker_budget_exceeded():
    """예산 초과 시 Fallback 플래그 테스트"""
    tracker = CostTracker(max_cost=0.10, cost_per_image=0.04)
    tracker.record_flux_image()  # 0.04
    tracker.record_flux_image()  # 0.08
    tracker.record_flux_image()  # 0.12 — 초과!
    assert tracker.is_within_budget is False
    assert tracker.should_fallback is True


def test_cost_tracker_free_images_dont_count():
    """무료 이미지는 비용에 영향 없음"""
    tracker = CostTracker(max_cost=0.10, cost_per_image=0.04)
    tracker.record_free_image()
    tracker.record_free_image()
    tracker.record_free_image()
    assert tracker.total_cost == 0.0
    assert tracker.is_within_budget is True
    assert tracker.free_count == 3


def test_cost_tracker_cost_report():
    """비용 보고서 생성 테스트"""
    tracker = CostTracker(max_cost=1.00, cost_per_image=0.04)
    for _ in range(5):
        tracker.record_flux_image()
    for _ in range(3):
        tracker.record_free_image()
    report = tracker.get_report()
    assert "5" in report  # flux count
    assert "3" in report  # free count
    assert "0.20" in report  # total cost


def test_cost_tracker_to_dict():
    """딕셔너리 직렬화 테스트"""
    tracker = CostTracker(max_cost=0.50, cost_per_image=0.04)
    tracker.record_flux_image()
    tracker.record_flux_image()
    tracker.record_free_image()

    d = tracker.to_dict()
    assert d["flux_count"] == 2
    assert d["free_count"] == 1
    assert d["total_cost"] == 0.08
    assert d["max_cost"] == 0.50
    assert d["within_budget"] is True
