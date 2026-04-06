"""
비주얼 플래너 — 대본 분석 → 장면별 이미지 프롬프트 + 효과 타입 추출

대본(스크립트)을 문장 단위로 분할하고,
각 문장의 문맥/감정에 따라 장면 유형(TENSION/INFO/CLIMAX/NEUTRAL)을 분류하며,
Flux AI용 영어 이미지 프롬프트와 Pexels 검색 쿼리를 생성합니다.
"""

import logging
import re
import json
from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Any, Optional
from pathlib import Path


class SegmentType(Enum):
    """장면 유형"""
    TENSION = "tension"       # 긴장/급변 — Ken Burns 효과
    INFO = "info"             # 정보 전달 — Slideshow
    CLIMAX = "climax"         # 클라이맥스 — Dynamic Mosaic
    NEUTRAL = "neutral"       # 일반 — Ken Burns (느린)


@dataclass
class VisualSegment:
    """시각적 장면 정보"""
    text: str
    segment_type: SegmentType
    flux_prompt: str
    pexels_query: str
    estimated_duration: float = 3.0  # 초


class VisualPlanner:
    """대본 분석 → 시각적 장면 계획"""

    # 긴장/급변 키워드
    TENSION_KEYWORDS = [
        "급락", "폭락", "하락", "붕괴", "공포", "패닉", "크래시",
        "폭등", "급등", "상승", "래리", "돌파", "급변동",
        "손실", "마진콜", "청산", "위험", "경고"
    ]

    # 정보 전달 키워드
    INFO_KEYWORDS = [
        "지표", "알고리즘", "전략", "원리", "구조", "시스템",
        "설계", "구현", "코드", "로직", "데이터", "분석",
        "RSI", "MACD", "이동평균", "볼린저", "거래량"
    ]

    # 클라이맥스 키워드
    CLIMAX_KEYWORDS = [
        "결론", "핵심", "중요", "핵심은", "가장", "결정적",
        "배운 점", "인사이트", "교훈", "마무리"
    ]

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)

    def analyze_script(self, script: str) -> List[VisualSegment]:
        """대본을 분석하여 시각적 장면 목록 생성"""
        self.logger.info(f"대본 분석 시작 (길이: {len(script)}자)")

        # 문장 분할 (마침표, 물음표, 느낌표 기준)
        sentences = re.split(r'(?<=[.!?])\s+', script)
        sentences = [s.strip() for s in sentences if s.strip()]

        segments = []
        for sentence in sentences:
            seg_type = self._classify_segment(sentence)
            flux_prompt = self._generate_flux_prompt(sentence, seg_type)
            pexels_query = self._generate_pexels_query(sentence, seg_type)

            seg = VisualSegment(
                text=sentence,
                segment_type=seg_type,
                flux_prompt=flux_prompt,
                pexels_query=pexels_query,
            )
            segments.append(seg)

        self.logger.info(f"대본 분석 완료: {len(segments)}개 장면")
        return segments

    def _classify_segment(self, text: str) -> SegmentType:
        """텍스트의 감정/문맥 분석 → 장면 유형 분류"""
        text_lower = text.lower()

        # 클라이맥스 먼저 체크 (우선순위 높음)
        for kw in self.CLIMAX_KEYWORDS:
            if kw in text_lower:
                return SegmentType.CLIMAX

        # 긴장/급변 체크
        for kw in self.TENSION_KEYWORDS:
            if kw in text_lower:
                return SegmentType.TENSION

        # 정보 전달 체크
        for kw in self.INFO_KEYWORDS:
            if kw in text_lower:
                return SegmentType.INFO

        return SegmentType.NEUTRAL

    def _generate_flux_prompt(self, text: str, seg_type: SegmentType) -> str:
        """Flux AI용 영어 이미지 프롬프트 생성"""
        base_prompts = {
            SegmentType.TENSION: (
                "Dramatic financial scene, {subject}, red and green charts, "
                "cinematic lighting, high contrast, professional news photography style, 4k, photorealistic"
            ),
            SegmentType.INFO: (
                "Clean technical diagram, {subject}, modern infographic style, "
                "dark background with white elements, professional, 4k, photorealistic"
            ),
            SegmentType.CLIMAX: (
                "Powerful financial moment, {subject}, dramatic composition, "
                "cinematic depth of field, warm accent lighting, professional photography, 4k, photorealistic"
            ),
            SegmentType.NEUTRAL: (
                "Professional crypto/tech scene, {subject}, modern office or trading setup, "
                "clean minimal aesthetic, 4k, photorealistic"
            ),
        }

        subject = self._extract_subject(text)
        template = base_prompts.get(seg_type, base_prompts[SegmentType.NEUTRAL])
        return template.format(subject=subject)

    def _extract_subject(self, text: str) -> str:
        """텍스트에서 핵심 주제어 추출 (간단 휴리스틱)"""
        crypto_terms = ["비트코인", "비트 coin", "BTC", "이더리움", "ETH", "알트코인", "코인"]
        market_terms = ["시장", "거래소", "차트", "수익률", "손절", "익절", "변동성"]

        for term in crypto_terms + market_terms:
            if term in text:
                return term

        return "cryptocurrency trading"  # 기본값

    def _generate_pexels_query(self, text: str, seg_type: SegmentType) -> str:
        """Pexels 검색용 키워드 생성"""
        type_tags = {
            SegmentType.TENSION: "stock market crash trading",
            SegmentType.INFO: "cryptocurrency technology data",
            SegmentType.CLIMAX: "bitcoin trading success",
            SegmentType.NEUTRAL: "cryptocurrency blockchain",
        }
        return type_tags.get(seg_type, "cryptocurrency trading")

    def create_manifest(self, script: str, output_path: Optional[str] = None) -> Dict[str, Any]:
        """visual_manifest.json 생성"""
        segments = self.analyze_script(script)

        manifest = {
            "version": "1.0",
            "segments": [
                {
                    "text": s.text,
                    "type": s.segment_type.value,
                    "flux_prompt": s.flux_prompt,
                    "pexels_query": s.pexels_query,
                    "estimated_duration": s.estimated_duration,
                }
                for s in segments
            ],
            "total_segments": len(segments),
        }

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)
            self.logger.info(f"Visual manifest 저장: {output_path}")

        return manifest
