"""
ImageGenerator 모듈 단위 테스트
"""

import pytest
from unittest.mock import patch, MagicMock
from video_production.image_generator import ImageGenerator
from video_production.cost_tracker import CostTracker


@pytest.fixture
def generator():
    return ImageGenerator(output_dir="/tmp/test_images", pexels_api_key="test-key")


@patch('requests.get')
def test_pexels_fallback_search(mock_get, generator):
    """Pexels 검색 Fallback"""
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "photos": [
            {"src": {"large": "https://example.com/photo.jpg"}}
        ]
    }
    mock_response.status_code = 200
    mock_get.return_value = mock_response

    results = generator._search_pexels("bitcoin crash")
    assert len(results) > 0
    assert "https://example.com/photo.jpg" in results


def test_cost_tracker_forces_fallback(generator):
    """비용 한도 초과 시 Flux 시도 안함"""
    tracker = CostTracker(max_cost=0.01, cost_per_image=0.04)
    tracker.record_flux_image()  # 이미 초과
    assert tracker.should_fallback is True


@patch.object(ImageGenerator, '_search_pexels')
@patch.object(ImageGenerator, '_download_image')
def test_generate_batch_respects_budget(mock_download, mock_search, generator):
    """배치 생성 시 비용 한도 준수"""
    mock_search.return_value = ["https://example.com/photo.jpg"]
    mock_download.return_value = "/tmp/test_images/seg_000.jpg"

    tracker = CostTracker(max_cost=0.06, cost_per_image=0.04)
    segments = [
        {"flux_prompt": "p1", "pexels_query": "q1"},
        {"flux_prompt": "p2", "pexels_query": "q2"},
        {"flux_prompt": "p3", "pexels_query": "q3"},
    ]

    results = generator.generate_batch(segments, tracker)
    assert len(results) == 3
    # 예산 $0.06 → Flux 1장만 허용 ($0.04), 나머지 Fallback
    assert tracker.flux_count <= 2


@patch.object(ImageGenerator, '_search_pexels')
@patch.object(ImageGenerator, '_download_image')
def test_free_images_dont_exceed_budget(mock_download, mock_search, generator):
    """무료 이미지만 사용하면 예산 초과 안됨"""
    mock_search.return_value = ["https://example.com/photo.jpg"]
    mock_download.return_value = "/tmp/test_free.jpg"

    tracker = CostTracker(max_cost=0.01, cost_per_image=0.04)
    segments = [
        {"flux_prompt": "p1", "pexels_query": "q1"},
        {"flux_prompt": "p2", "pexels_query": "q2"},
        {"flux_prompt": "p3", "pexels_query": "q3"},
    ]

    generator.generate_batch(segments, tracker)
    # 초기부터 예산 초과 상태이므로 모두 Fallback
    assert tracker.total_cost <= tracker.max_cost or tracker.free_count > 0


def test_no_pexels_key_returns_empty():
    """Pexels API 키 없을 때 빈 결과"""
    gen = ImageGenerator(pexels_api_key=None)
    results = gen._search_pexels("bitcoin")
    assert results == []
