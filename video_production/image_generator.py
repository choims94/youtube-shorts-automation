"""
이미지 생성기 — Flux AI (우선) + Pexels (Fallback) 하이브리드

Hermes Agent의 image_generate tool을 최우선으로 사용하고,
standalone 실행 시 Pexels API로 fallback합니다.
"""

import os
import logging
import requests
from typing import List, Optional, Dict, Any
from pathlib import Path

from video_production.cost_tracker import CostTracker


class ImageGenerator:
    """하이브리드 이미지 생성 (Flux AI 우선 → Pexels Fallback)"""

    def __init__(
        self,
        output_dir: str = "/tmp/youtube_shorts_images",
        pexels_api_key: Optional[str] = None,
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.pexels_api_key = pexels_api_key or os.getenv("PEXELS_API_KEY")
        self.logger = logging.getLogger(self.__class__.__name__)

    def generate_batch(
        self,
        segments: List[Dict[str, str]],
        cost_tracker: CostTracker,
        image_dir: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        여러 세그먼트의 이미지를 일괄 생성

        Args:
            segments: VisualPlanner가 생성한 세그먼트 목록
            cost_tracker: 비용 추적기
            image_dir: 이미지 저장 디렉토리 (None이면 기본값)

        Returns:
            [{"segment_idx": int, "image_path": str, "source": "flux"|"pexels"}, ...]
        """
        results = []
        target_dir = Path(image_dir) if image_dir else self.output_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        for idx, seg in enumerate(segments):
            flux_prompt = seg.get("flux_prompt", "")
            pexels_query = seg.get("pexels_query", "")

            image_path = self.generate_with_fallback(
                flux_prompt=flux_prompt,
                pexels_query=pexels_query,
                cost_tracker=cost_tracker,
                output_path=str(target_dir / f"seg_{idx:03d}.jpg"),
            )

            source = "flux" if (
                image_path and Path(image_path).exists()
                and idx < cost_tracker.flux_count
            ) else "pexels"

            results.append({
                "segment_idx": idx,
                "image_path": image_path,
                "source": source,
            })

        self.logger.info(f"배치 이미지 생성 완료: {len(results)}장")
        return results

    def generate_with_fallback(
        self,
        flux_prompt: str,
        pexels_query: str,
        cost_tracker: CostTracker,
        output_path: str,
    ) -> Optional[str]:
        """
        Flux AI 시도 → 실패/비용초과 시 Pexels Fallback

        Returns:
            생성된 이미지 파일 경로 (실패 시 None)
        """
        # 1. 비용 초과 체크
        if cost_tracker.should_fallback:
            self.logger.info("비용 한도 초과 — Pexels 무료 이미지 사용")
            result = self._search_and_download_pexels(pexels_query, output_path)
            if result:
                cost_tracker.record_free_image()
            return result

        # 2. Flux AI 시도 (Hermes Agent 환경에서는 image_generate tool 사용)
        # Standalone 모드에서는 별도 API 없으므로 Peless Fallback
        try:
            self.logger.info(f"Flux AI 시도: {flux_prompt[:50]}...")
            image_url = self._try_flux_api(flux_prompt)
            if image_url:
                self._download_image(image_url, output_path)
                cost_tracker.record_flux_image()
                self.logger.info(f"Flux AI 성공: {output_path}")
                return output_path
        except Exception as e:
            self.logger.warning(f"Flux AI 실패, Fallback: {e}")

        # 3. Pexels Fallback
        self.logger.info("Pexels 무료 이미지 검색으로 전환")
        result = self._search_and_download_pexels(pexels_query, output_path)
        if result:
            cost_tracker.record_free_image()
        return result

    def _try_flux_api(self, prompt: str, aspect_ratio: str = "portrait") -> Optional[str]:
        """
        Flux 2 Pro API 호출 시도

        Hermes Agent 환경: image_generate tool을 통해 자동 처리됨.
        Standalone 모드: 별도 API 키 필요 → 현재는 None 반환 (Fallback 트리거)
        """
        # NOTE: 실제 Flux API 연도는 Hermes Agent의 image_generate tool을 사용
        # standalone에서는 환경변수 FLUX_API_KEY가 없으면 바로 None 반환
        if not os.getenv("FLUX_API_KEY"):
            self.logger.debug("FLUX_API_KEY 없음 — Pexels Fallback 사용")
            return None

        # 향후 구현: REST API 직접 호출
        self.logger.info("Flux API 직접 호출은 준비 중 — Pexels Fallback 사용")
        return None

    def _search_pexels(self, query: str) -> List[str]:
        """Pexels API에서 이미지 URL 목록 검색"""
        if not self.pexels_api_key:
            self.logger.warning("Pexels API 키 없음")
            return []

        url = "https://api.pexels.com/v1/search"
        headers = {"Authorization": self.pexels_api_key}
        params = {
            "query": query,
            "per_page": 5,
            "orientation": "vertical",
        }

        try:
            resp = requests.get(url, headers=headers, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            urls = [p["src"]["large"] for p in data.get("photos", [])]
            self.logger.info(f"Pexels 검색 결과: {len(urls)}장 (쿼리: {query})")
            return urls
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Pexels API 오류: {e}")
            return []

    def _search_and_download_pexels(
        self, query: str, output_path: str
    ) -> Optional[str]:
        """Pexels 검색 후 첫 번째 결과 다운로드"""
        urls = self._search_pexels(query)
        if not urls:
            self.logger.warning(f"Pexels 검색 결과 없음: {query}")
            return None
        return self._download_image(urls[0], output_path)

    def _download_image(self, url: str, output_path: str) -> Optional[str]:
        """이미지 URL → 로컬 파일 다운로드"""
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(resp.content)
            self.logger.info(f"이미지 다운로드 완료: {output_path}")
            return output_path
        except Exception as e:
            self.logger.error(f"이미지 다운로드 실패: {e}")
            return None
