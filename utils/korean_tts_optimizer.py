"""
한국어 TTS 발음 최적화

Edge-TTS에서 자연스러운 한국어 발음을 위해
영어 약어, 숫자, 통화 기호 등을 한국어 발음으로 변환합니다.

Author: 최팀장
Created: 2026-04-06
"""

import re
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


class KoreanTTSOptimizer:
    """Edge-TTS 한국어 발음 최적화"""
    
    # 기술 용어 발음 매핑
    TECH_ABBREVIATIONS = {
        # 암호화폐 용어
        "BTC": "비티씨",
        "ETH": "이에스씨",
        "USDT": "유에스디티",
        "USDC": "유에스디씨",
        "RSI": "알에스아이",
        "MACD": "맥디",
        "BB": "비비",
        "EMA": "이엠에이",
        "SMA": "에스에무에이",
        "ATR": "에이티알",
        "API": "에이피아이",
        "UI": "유아이",
        "UX": "유엑스",
        "AI": "에이아이",
        "ML": "엠엘",
        "LLM": "엘엘엠",
        
        # 거래 용어
        "PnL": "피앤엘",
        "ROI": "알오아이",
        "APR": "에이피알",
        "APY": "에이피와이",
        "TVL": "티브이엘",
        "DEX": "디엑스",
        "CEX": "씨엑스",
        "DeFi": "디파이",
        "NFT": "엔에프티",
        "DAO": "디에이오",
    }
    
    # 통화 기호 변환
    CURRENCY_PATTERNS = [
        (r'\$(\d+\.?\d*)', r'\1달러'),
        (r'(\d+\.?\d*)\$', r'\1달러'),
        (r'€(\d+\.?\d*)', r'\1유로'),
        (r'₩(\d+\.?\d*)', r'\1원'),
    ]
    
    _PERCENT_PATTERN = r'(\d+\.?\d*)\s*%'
    
    # 퍼센트 기호
    PERCENT_PATTERN = r'(\d+\.?\d*)\s*%'
    
    def __init__(self):
        self._compiled_patterns = []
        self._compiled_pct_patterns = []
    
    def _compile_currency_patterns(self):
        """통화 패턴 사전 컴파일"""
        self._compiled_patterns = [
            (re.compile(pattern), replacement)
            for pattern, replacement in self.CURRENCY_PATTERNS
        ]
    
    def optimize_pronunciation(self, text: str) -> str:
        """
        문장의 발음을 최적화
        
        Args:
            text: 원본 텍스트
            
        Returns:
            발음이 최적화된 텍스트
        """
        if not self._compiled_patterns:
            self._compile_currency_patterns()
        
        result = text
        
        # 1. 기술 약어 변환 (대문자 우선)
        result = self._convert_abbreviations(result)
        
        # 2. 통화 기호 변환
        result = self._convert_currencies(result)
        
        # 3. 퍼센트 변환
        result = self._convert_percentages(result)
        
        # 4. 숫자 읽기 최적화
        result = self._optimize_number_reading(result)
        
        # 5. 영한 혼합 처리
        result = self._fix_english_korean_mixing(result)
        
        return result
    
    def _convert_abbreviations(self, text: str) -> str:
        """기술 약어를 한국어 발음으로 변환"""
        # 단어 단위로 매칭
        words = re.findall(r'\b[A-Z]+\b', text)
        for word in words:
            if word in self.TECH_ABBREVIATIONS:
                text = text.replace(f' {word} ', f' {self.TECH_ABBREVIATIONS[word]} ')
                text = text.replace(f' {word}.', f' {self.TECH_ABBREVIATIONS[word]}.')
                text = text.replace(f' {word},', f' {self.TECH_ABBREVIATIONS[word]},')
                text = text.replace(f'"{word}"', f'"{self.TECH_ABBREVIATIONS[word]}"')
        return text
    
    def _convert_currencies(self, text: str) -> str:
        """통화 기호를 한국어로 변환"""
        if not self._compiled_patterns:
            self._compile_currency_patterns()
        for pattern, replacement in self._compiled_patterns:
            text = pattern.sub(replacement, text)
        return text
    
    def _convert_percentages(self, text: str) -> str:
        """퍼센트 기호를 한국어로 변환"""
        return re.sub(self.PERCENT_PATTERN, r'\1퍼센트', text)
    
    def _optimize_number_reading(self, text: str) -> str:
        """숫자 읽기 최적화"""
        # 소수점이 있는 큰 숫자: 1,234.56 -> 천이백삼십사점오육
        # 간단하게 쉼표 제거만 (실제 변환은 TTS 엔진에 맡김)
        text = re.sub(r'(\d),(\d)', r'\1\2', text)
        return text
    
    def _fix_english_korean_mixing(self, text: str) -> str:
        """영한 혼합 문장 자연스럽게 처리"""
        # 영어 단어 주변에 적절한 공백 추가
        text = re.sub(r'([가-힣])([A-Za-z])', r'\1 \2', text)
        text = re.sub(r'([A-Za-z])([가-힣])', r'\1 \2', text)
        return text
    
    def add_natural_pauses(self, text: str) -> str:
        """
        자연스러운 일시 추가
        
        TTS가 너무 빠르게 읽는 것을 방지하기 위해
        문장 구조에 따라 적절한 쉼표/일시 추가
        
        Args:
            text: 원본 텍스트
            
        Returns:
        일시 추가
        """
        sentences = re.split(r'[.!?]+', text)
        result = []
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            # 긴 문장은 자연스럽게 나누기
            if len(sentence) > 50:
                # 쉼표가 없으면 추가
                if ',' not in sentence:
                    # 조사 기준으로 나누기
                    sentence = re.sub(r'(\s)(는|은|이|가|를|을|에|의|로|으로)\s', 
                                     r'\1\2, ', sentence)
            
            result.append(sentence)
        
        return '. '.join(result) + '.' if result else text


# 모듈 수준 간편 함수
_optimizer = KoreanTTSOptimizer()

def optimize_tts_text(text: str) -> str:
    """간편 TTS 텍스트 최적화"""
    return _optimizer.optimize_pronunciation(text)
