"""
한국어 품질 모듈 테스트

한국어 폰트, TTS 최적화, 제목 최적화, 법적 용어 테스트

Author: 최팀장
Created: 2026-04-06
"""

import unittest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

# 프로젝트 루트 경로 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class TestKoreanFontManager(unittest.TestCase):
    """한국어 폰트 관리자 테스트"""
    
    def test_font_detection(self):
        """폰트 감지 테스트"""
        from utils.korean_font_manager import KoreanFontManager
        
        manager = KoreanFontManager()
        font = manager.detected_font
        
        # 감지 결과가 None이 아니어야 함 (fallback 있음)
        self.assertIsNotNone(font)
        self.assertIsInstance(font, str)
        self.assertGreater(len(font), 0)
    
    def test_fallback_chain(self):
        """폰트 폴백 체인 테스트"""
        from utils.korean_font_manager import KoreanFontManager
        
        manager = KoreanFontManager()
        chain = manager.get_fallback_chain()
        
        self.assertIsInstance(chain, list)
        self.assertGreater(len(chain), 0)
        # 모두 문자열이어야 함
        self.assertTrue(all(isinstance(f, str) for f in chain))
    
    def test_setup_matplotlib_korean(self):
        """matplotlib 한국어 설정 테스트"""
        from utils.korean_font_manager import setup_korean_font
        
        with patch.dict('sys.modules', {
            'matplotlib.pyplot': MagicMock(),
            'matplotlib': MagicMock(),
        }):
            result = setup_korean_font()
            self.assertIsInstance(result, str)
            self.assertGreater(len(result), 0)


class TestKoreanTTSOptimizer(unittest.TestCase):
    """한국어 TTS 발음 최적화 테스트"""
    
    def test_tech_abbreviation_conversion(self):
        """기술 약어 변환 테스트"""
        from utils.korean_tts_optimizer import KoreanTTSOptimizer
        
        optimizer = KoreanTTSOptimizer()
        
        # BTC → 비티씨
        result = optimizer._convert_abbreviations(" BTC ")
        self.assertIn("비티씨", result)
        
        # RSI → 알에스아이
        result = optimizer._convert_abbreviations(" RSI ")
        self.assertIn("알에스아이", result)
    
    def test_currency_conversion(self):
        """통화 기호 변환 테스트"""
        from utils.korean_tts_optimizer import KoreanTTSOptimizer
        
        optimizer = KoreanTTSOptimizer()
        
        # $45.50 → 45.50달러
        result = optimizer._convert_currencies("가격은 $45.50 입니다")
        self.assertIn("45.50달러", result)
        
        # ₩10000 → 10000원
        result = optimizer._convert_currencies("비용은 ₩10000 입니다")
        self.assertIn("10000원", result)
    
    def test_percent_conversion(self):
        """퍼센트 변환 테스트"""
        from utils.korean_tts_optimizer import KoreanTTSOptimizer
        
        optimizer = KoreanTTSOptimizer()
        
        result = optimizer._convert_percentages("수익률 15.5% 달성")
        self.assertIn("15.5퍼센트", result)
    
    def test_full_optimization(self):
        """전체 최적화 테스트"""
        from utils.korean_tts_optimizer import optimize_tts_text
        
        text = "BTC RSI 전략으로 $50 수익, 승률 75% 달성"
        result = optimize_tts_text(text)
        
        # 통화, 약어, 퍼센트가 모두 변환되었는지 확인
        self.assertIn("달러", result)
        self.assertIn("퍼센트", result)
        self.assertIn("달러", result)  # $ → 달러


class TestKoreanLegalTerms(unittest.TestCase):
    """한국어 법적 용어 테스트"""
    
    def test_get_disclaimer(self):
        """면책 문구 가져오기 테스트"""
        from utils.korean_title_optimizer import KoreanLegalTerms
        
        disclaimer = KoreanLegalTerms.get_disclaimer("investment_advice")
        self.assertIn("투자 조언", disclaimer)
        self.assertIn("개발 경험", disclaimer)
    
    def test_forbidden_replacement(self):
        """금지 표현 대체 테스트"""
        from utils.korean_title_optimizer import KoreanLegalTerms
        
        text = "이 전략은 무조건 수익을 보장합니다. 100% 성공!"
        result = KoreanLegalTerms.replace_forbidden(text)
        
        self.assertNotIn("무조건 수익", result)
        self.assertNotIn("100% 성공", result)
    
    def test_safety_validation_pass(self):
        """안전성 검증 통과 테스트"""
        from utils.korean_title_optimizer import KoreanLegalTerms
        
        safe_text = "이 영상은 투자 조언이 아닌 개발 경험 공유입니다"
        is_safe, issues = KoreanLegalTerms.validate_safety(safe_text)
        
        self.assertTrue(is_safe)
        self.assertEqual(len(issues), 0)
    
    def test_safety_validation_fail(self):
        """안전성 검증 실패 테스트"""
        from utils.korean_title_optimizer import KoreanLegalTerms
        
        unsafe_text = "이 전략은 무조건 수익을 보장합니다!"
        is_safe, issues = KoreanLegalTerms.validate_safety(unsafe_text)
        
        self.assertFalse(is_safe)
        self.assertGreater(len(issues), 0)


class TestKoreanTitleOptimizer(unittest.TestCase):
    """한국어 제목 최적화 테스트"""
    
    def test_clickbait_assessment_appropriate(self):
        """적절한 클릭베이트 평가"""
        from utils.korean_title_optimizer import KoreanTitleOptimizer
        
        optimizer = KoreanTitleOptimizer()
        
        # 면책 문구가 포함된 안전한 제목
        safe_title = "자동매매봇 RSI 전략 분석 - 개발 경험 공유"
        result = optimizer.optimize_title(safe_title)
        
        self.assertEqual(result.clickbait_level, "적절")
    
    def test_clickbait_assessment_excessive(self):
        """과도한 클릭베이트 평가"""
        from utils.korean_title_optimizer import KoreanTitleOptimizer
        
        optimizer = KoreanTitleOptimizer()
        result = optimizer.optimize_title("[충격] 미쳤다ㅜㅜ 대박!!!!!")
        
        self.assertEqual(result.clickbait_level, "과도")
        self.assertLess(result.score, 0.6)
    
    def test_grammar_check_too_long(self):
        """문법 검사 - 너무 긴 제목"""
        from utils.korean_title_optimizer import KoreanTitleOptimizer
        
        optimizer = KoreanTitleOptimizer()
        long_title = "a" * 100
        result = optimizer.optimized_title = optimizer.optimize_title(long_title)
        
        self.assertFalse(optimizer._check_korean_grammar(long_title))
    
    def test_grammar_check_consecutive_special_chars(self):
        """문법 검사 - 연속 특수문자"""
        from utils.korean_title_optimizer import KoreanTitleOptimizer
        
        optimizer = KoreanTitleOptimizer()
        self.assertFalse(optimizer._check_korean_grammar("title!!!!"))
        self.assertFalse(optimizer._check_korean_grammar("title???"))
    
    def test_score_calculation(self):
        """점수 계산 테스트"""
        from utils.korean_title_optimizer import KoreanTitleOptimizer
        
        optimizer = KoreanTitleOptimizer()
        
        # 좋은 제목 = 높은 점수
        good_score = optimizer._calculate_score("적절", True, True)
        self.assertGreater(good_score, 0.8)
        
        # 나쁜 제목 = 낮은 점수
        bad_score = optimizer._calculate_score("과도", False, False)
        self.assertLess(bad_score, 0.5)
        
        # 점수 범위는 0.0 ~ 1.0 사이
        self.assertGreaterEqual(good_score, 0.0)
        self.assertLessEqual(good_score, 1.0)
        self.assertGreaterEqual(bad_score, 0.0)
        self.assertLessEqual(bad_score, 1.0)


if __name__ == '__main__':
    unittest.main()
