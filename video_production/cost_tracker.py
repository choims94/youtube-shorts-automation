"""
비용 추적기 — AI 이미지 생성 비용 실시간 관리

Flux AI 이미지 생성 비용을 추적하고, 예산 초과 시
무료 이미지(Pexels)로 자동 전환(Fallback)을 결정합니다.
"""

import logging
from typing import Dict, Any


class CostTracker:
    """실시간 비용 추적 및 한도 초과 시 Fallback 제어"""

    def __init__(self, max_cost: float = 1.00, cost_per_image: float = 0.04):
        self.max_cost = max_cost
        self.cost_per_image = cost_per_image
        self.flux_count = 0
        self.free_count = 0
        self.total_cost = 0.0
        self.logger = logging.getLogger(self.__class__.__name__)

    @property
    def is_within_budget(self) -> bool:
        """예산 범위 내인지 확인"""
        return self.total_cost <= self.max_cost

    @property
    def should_fallback(self) -> bool:
        """무료 이미지로 전환해야 하는지 확인"""
        return not self.is_within_budget

    def record_flux_image(self) -> None:
        """Flux AI 이미지 생성 기록 (비용 차감)"""
        self.flux_count += 1
        self.total_cost += self.cost_per_image
        if self.should_fallback:
            self.logger.warning(
                f"비용 한도 초과! ${self.total_cost:.2f} / ${self.max_cost:.2f} — "
                f"이제 무료 이미지로 전환됩니다."
            )

    def record_free_image(self) -> None:
        """무료 이미지 사용 기록 (비용 없음)"""
        self.free_count += 1

    def get_report(self) -> str:
        """비용 사용 보고서 생성"""
        return (
            f"=== 비용 리포트 ===\n"
            f"Flux AI 이미지: {self.flux_count}장 (${self.flux_count * self.cost_per_image:.2f})\n"
            f"무료 이미지: {self.free_count}장 ($0.00)\n"
            f"총 비용: ${self.total_cost:.2f} / ${self.max_cost:.2f}\n"
            f"예산 내: {'✅ YES' if self.is_within_budget else '❌ NO — Fallback 활성화'}"
        )

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리 직렬화"""
        return {
            "flux_count": self.flux_count,
            "free_count": self.free_count,
            "total_cost": round(self.total_cost, 2),
            "max_cost": self.max_cost,
            "within_budget": self.is_within_budget,
        }
