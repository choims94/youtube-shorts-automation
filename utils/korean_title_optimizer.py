"""
한국어 법적 용어 및 제목 최적화

Legal 용어 자연스러운 한국어 번역과 
클릭베이트 수준 조절을 담당합니다.

Author: 최팀장
Created: 2026-04-06
"""

import re
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class TitleQuality:
    """제목 품질 평가 결과"""
    original: str
    optimized: str
    is_safe: bool
    clickbait_level: str  # "적절", "보통", "과도"
    issues: List[str]
    score: float  # 0.0 ~ 1.0


class KoreanLegalTerms:
    """한국어 법적 용어 시스템"""
    
    # 투자자문업법 관련 표준 용어
    LEGAL_DISCLAIMERS = {
        "investment_advice": "이 영상은 투자 조언이 아닌 개발 경험 공유입니다",
        "educational_purpose": "교육 목적의 기술 공유입니다",
        "personal_experiment": "개인적 실험 프로젝트의 일환입니다",
        "no_guarantee": "과거 수익이 미래 수익을 보장하지 않습니다",
        "risk_warning": "자동매매에는 손실 위험이 수반됩니다",
    }
    
    # 금지 표현 → 대체 표현 매핑
    FORBIDDEN_REPLACEMENTS = {
        "무조건 수익": "실험적 수익",
        "100% 성공": "높은 승률",
        "따라하면 돈": "참고용으로만",
        "투자 추천": "개발 기록 공유",
        "매수하세요": "매수 로직 작동",
        "매도하세요": "매도 로직 작동",
        "수익 보장": "실험 결과",
        "확실한 수익": "관찰된 결과",
        "위험 없는": "관리된 리스크",
        "따라만 하면": "참고하시면",
        "누구나 가능": "자동화 가능한",
        "즉시 수익": "빠른 결과",
    }
    
    @classmethod
    def get_disclaimer(cls, key: str) -> str:
        """면책 문구 가져오기"""
        return cls.LEGAL_DISCLAIMERS.get(key, "개발 경험 공유입니다")
    
    @classmethod
    def replace_forbidden(cls, text: str) -> str:
        """금지 표현을 안전한 표현으로 대체"""
        result = text
        for forbidden, safe in cls.FORBIDDEN_REPLACEMENTS.items():
            result = result.replace(forbidden, safe)
        return result
    
    @classmethod
    def validate_safety(cls, text: str) -> tuple[bool, List[str]]:
        """법적 안전성 검증"""
        issues = []
        
        # 금지 표현 체크
        for forbidden in cls.FORBIDDEN_REPLACEMENTS.keys():
            if forbidden in text:
                issues.append(f"금지 표현 감지: '{forbidden}'")
        
        # 면책 문구 포함 여부 (대략적 체크)
        has_disclaimer = any(
            d in text for d in cls.LEGAL_DISCLAIMERS.values()
        )
        
        if not has_disclaimer and not issues:
            issues.append("면책 문구 누락")
        
        is_safe = len(issues) == 0
        return is_safe, issues


class KoreanTitleOptimizer:
    """한국어 제목 최적화"""
    
    # 한국어 감정 표현 템플릿
    EMOTION_TEMPLATES = [
        "{title}!",                    # 감탄사 추가
        "어? {title}",               # 호기심 유발
        "{title}... 놀라운 결과",     # 결과 강조
        "{title} - 개발자의 시선",   # 전문성 강조
    ]
    
    # 클릭베이트 과잉 패턴
    CLICKBAIT_PATTERNS = [
        r'\[충격\]',
        r'\[대박\]',
        r'미쳤다',
        'ㄷㄷ',
        'ㅋㅋ',
        r'!!!!!',
        '대박',
        '폭풍',
        '핵꿀잼',
    ]
    
    def __init__(self):
        self.legal_terms = KoreanLegalTerms()
        self._compiled_patterns = [
            re.compile(p) for p in self.CLICKBAIT_PATTERNS
        ]
    
    def optimize_title(self, title: str) -> TitleQuality:
        """
        제목 최적화 및 품질 평가
        
        Args:
            title: 원본 제목
            
        Returns:
            TitleQuality 평가 결과
        """
        # 1. 금지 표현 대체
        optimized = self.legal_terms.replace_forbidden(title)
        
        # 2. 클릭베이트 수준 평가
        clickbait_level = self._assess_clickbait(optimized)
        
        # 3. 감정 표현 추가 (과도한 클릭베이트가 아닌 경우)
        if clickbait_level != "과도":
            optimized = self._add_korean_emotion(optimized)
        
        # 4. 문법 체크
        grammar_ok = self._check_korean_grammar(optimized)
        
        # 5. 안전성 검증
        is_safe, issues = self.legal_terms.validate_safety(optimized)
        
        # 6. 점수 계산
        score = self._calculate_score(
            clickbait_level, grammar_ok, is_safe
        )
        
        return TitleQuality(
            original=title,
            optimized=optimized,
            is_safe=is_safe,
            clickbait_level=clickbait_level,
            issues=issues,
            score=score,
        )
    
    def _assess_clickbait(self, title: str) -> str:
        """클릭베이트 수준 평가"""
        matches = sum(
            1 for pattern in self._compiled_patterns
            if pattern.search(title)
        )
        
        if matches >= 2:
            return "과도"
        elif matches == 1:
            return "보통"
        return "적절"
    
    def _add_korean_emotion(self, title: str) -> str:
        """자연스러운 한국어 감정 표현 추가"""
        # 너무 짧거나 이미 감정이 있으면 생략
        if len(title) < 5 or '!' in title or '?' in title:
            return title
        
        # 제목 특성에 따라 적절한 이모션 선택
        if any(word in title for word in ['수익', '벌었', 'プラス']):
            return f"{title}!"
        elif any(word in title for word in ['분석', '전략', '알고리즘']):
            return f"{title} - 개발자의 시선"
        elif any(word in title for word in ['실패', '손실', '버그']):
            return f"{title}... 교훈"
        
        return title
    
    def _check_korean_grammar(self, title: str) -> bool:
        """기본 한국어 문법 검사"""
        # 너무 긴 제목
        if len(title) > 60:
            return False
        
        # 연속된 특수문자
        if re.search(r'[!]{3,}|[?]{3,}|[.]{3,}', title):
            return False
        
        # 영한 혼합 시 공백 확인
        if re.search(r'[가-힣][A-Za-z]', title) or re.search(r'[A-Za-z][가-힣]', title):
            return False  # 공백 없이 혼합되면 문법 오류
        
        return True
    
    def _calculate_score(self, clickbait: str, grammar_ok: bool, is_safe: bool) -> float:
        """제목 품질 점수 계산"""
        score = 1.0
        
        # 클릭베이트 감점
        if clickbait == "과도":
            score -= 0.4
        elif clickbait == "보통":
            score -= 0.1
        
        # 문법 감점
        if not grammar_ok:
            score -= 0.2
        
        # 안전성 감점
        if not is_safe:
            score -= 0.3
        
        return max(0.0, min(1.0, score))


# 모듈 수준 간편 함수
_title_optimizer: Optional[KoreanTitleOptimizer] = None

def optimize_korean_title(title: str) -> TitleQuality:
    """간편 제목 최적화"""
    global _title_optimizer
    if _title_optimizer is None:
        _title_optimizer = KoreanTitleOptimizer()
    return _title_optimizer.optimize_title(title)
