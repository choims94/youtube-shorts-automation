"""
스크립트 생성기

Claude API를 사용하여 자동매매봇 데이터를 기반으로 
YouTube Shorts용 대본을 생성하는 고수준 인터페이스입니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass
import json
import re

from .claude_client import ClaudeClient, GenerationRequest


@dataclass
class ScriptData:
    """생성된 스크립트 데이터"""
    script: str
    titles: List[str]
    format_type: str
    estimated_duration: int  # 초
    word_count: int
    safety_check: Dict[str, Any]
    metadata: Dict[str, Any]
    
    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            'script': self.script,
            'titles': self.titles,
            'format_type': self.format_type,
            'estimated_duration': self.estimated_duration,
            'word_count': self.word_count,
            'safety_check': self.safety_check,
            'metadata': self.metadata,
            'generated_at': datetime.now().isoformat()
        }


class ScriptGenerator:
    """스크립트 생성기"""
    
    def __init__(self, claude_client: ClaudeClient, config: Dict[str, Any]):
        self.claude = claude_client
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 포맷별 설정
        self.format_configs = config.get('content_formats', {})
        
        # 시스템 프롬프트 로드
        self.system_prompts = self._load_system_prompts()
        
        # 생성 통계
        self.generation_stats = {
            'total_generated': 0,
            'format_a_count': 0,
            'format_b_count': 0,
            'format_c_count': 0,
            'total_cost': 0.0
        }
    
    async def generate_script(self, 
                            trading_data: Dict[str, Any],
                            content_format: str) -> ScriptData:
        """
        메인 스크립트 생성 메서드
        
        Args:
            trading_data: 자동매매봇 거래 데이터
            content_format: 콘텐츠 포맷 (format_a/b/c)
            
        Returns:
            완성된 스크립트 데이터
        """
        self.logger.info(f"{content_format} 포맷으로 스크립트 생성 시작")
        
        try:
            # 1. 대본 생성
            script_response = await self.claude.generate_script(
                trading_data=trading_data,
                content_format=content_format,
                system_prompt=self.system_prompts.get('script', '')
            )
            
            script = script_response.content
            
            # 2. 제목 생성 (병렬)
            titles_task = self.claude.generate_titles(script)
            
            # 3. 안전성 검토 (병렬)
            safety_task = self.claude.safety_check(script)
            
            # 병렬 작업 완료 대기
            titles, safety_check = await asyncio.gather(titles_task, safety_task)
            
            # 4. 메타데이터 생성
            metadata = self._generate_metadata(script, trading_data, script_response)
            
            # 5. 스크립트 데이터 구성
            script_data = ScriptData(
                script=script,
                titles=titles,
                format_type=content_format,
                estimated_duration=self._estimate_duration(script),
                word_count=self._count_words(script),
                safety_check=safety_check,
                metadata=metadata
            )
            
            # 6. 통계 업데이트
            self._update_stats(content_format, script_response.cost_estimate)
            
            # 7. 검증
            if not self._validate_script(script_data):
                raise ValueError("생성된 스크립트가 품질 기준을 만족하지 않습니다")
            
            self.logger.info(f"스크립트 생성 완료 - 길이: {script_data.word_count}자, 예상시간: {script_data.estimated_duration}초")
            
            return script_data
            
        except Exception as e:
            self.logger.error(f"스크립트 생성 실패: {e}")
            raise
    
    def generate_script_sync(self, 
                           trading_data: Dict[str, Any],
                           content_format: str) -> ScriptData:
        """동기 버전의 스크립트 생성"""
        return asyncio.run(self.generate_script(trading_data, content_format))
    
    def _load_system_prompts(self) -> Dict[str, str]:
        """시스템 프롬프트 로드"""
        prompts = {}
        
        # 기본 스크립트 시스템 프롬프트
        prompts['script'] = """
당신은 자동매매봇 개발자이자 YouTube 쇼츠 콘텐츠 크리에이터입니다.

핵심 원칙:
1. 투자 조언 절대 금지 - 순수한 개발 경험 공유
2. 솔직하고 자연스러운 톤 - 실패도 포함
3. 교육적 가치 필수 - 시청자가 배울 수 있는 내용
4. 법적 안전성 최우선 - 모든 표현 신중히

한국어 자연스러운 표현:
- "어? 오늘 봇이 좀 이상한데요?"
- "아 이거 왜 이렇게 나왔지?"
- "개발하면서 배운 점은..."
- "다음번엔 이렇게 개선해보려고요"

금지 표현:
- 투자 추천, 매수/매도 시점 제시
- 수익 보장, "무조건" 같은 확정적 표현
- 과도한 수익률 강조
- 따라하라는 지시

필수 포함:
- 실험적/개인적 프로젝트임을 명시
- 교육 목적 또는 개발 경험 공유임을 강조
- 투자 결정은 개인 책임임을 언급
"""
        
        return prompts
    
    def _estimate_duration(self, script: str) -> int:
        """스크립트 예상 읽기 시간 계산 (초)"""
        # 한국어 기준: 분당 약 300-400자
        # YouTube Shorts는 빠른 템포이므로 분당 450자로 계산
        word_count = self._count_words(script)
        estimated_seconds = (word_count / 450) * 60
        
        return max(30, min(90, int(estimated_seconds)))  # 30-90초 범위
    
    def _count_words(self, text: str) -> int:
        """한국어 문자 수 계산 (공백 제외)"""
        # 공백, 줄바꿈, 특수문자 제외하고 실제 콘텐츠 글자 수만 계산
        clean_text = re.sub(r'[\s\n\r\t]+', '', text)
        return len(clean_text)
    
    def _generate_metadata(self, 
                          script: str, 
                          trading_data: Dict[str, Any],
                          script_response) -> Dict[str, Any]:
        """메타데이터 생성"""
        return {
            'script_length_chars': len(script),
            'script_length_words': self._count_words(script),
            'ai_model_used': script_response.model_used,
            'generation_cost': script_response.cost_estimate,
            'generation_tokens': script_response.tokens_used,
            'trading_data_source': trading_data.get('data_source', 'unknown'),
            'trading_stats': {
                'total_trades': trading_data.get('daily_stats', {}).get('total_trades', 0),
                'total_profit_pct': trading_data.get('daily_stats', {}).get('total_profit_pct', 0),
                'win_rate': trading_data.get('daily_stats', {}).get('win_rate', 0)
            },
            'quality_indicators': {
                'has_hook': self._has_hook(script),
                'has_educational_content': self._has_educational_content(script),
                'has_disclaimer': self._has_disclaimer(script),
                'appropriate_length': 30 <= self._estimate_duration(script) <= 90
            }
        }
    
    def _validate_script(self, script_data: ScriptData) -> bool:
        """스크립트 품질 검증"""
        script = script_data.script
        
        # 1. 길이 검증
        if not (30 <= script_data.estimated_duration <= 90):
            self.logger.warning(f"스크립트 길이 부적절: {script_data.estimated_duration}초")
            return False
        
        # 2. 필수 요소 검증
        if not self._has_hook(script):
            self.logger.warning("스크립트에 훅이 없음")
            return False
        
        # 3. 금지 표현 검증
        forbidden_phrases = [
            "무조건 수익", "100% 성공", "따라하면", 
            "투자 추천", "매수하세요", "매도하세요"
        ]
        
        for phrase in forbidden_phrases:
            if phrase in script:
                self.logger.error(f"금지 표현 발견: {phrase}")
                return False
        
        # 4. 안전성 검증
        if not script_data.safety_check.get('safe', False):
            self.logger.warning("안전성 검토 실패")
            return False
        
        # 5. 제목 검증
        if len(script_data.titles) < 3:
            self.logger.warning("제목이 부족함 (최소 3개 필요)")
            return False
        
        return True
    
    def _has_hook(self, script: str) -> bool:
        """훅(시선 끄는 시작) 존재 확인"""
        first_sentence = script.split('.')[0] if script else ""
        
        hook_indicators = [
            "어?", "오늘", "이상한", "놀라운", "대박", 
            "실패", "성공", "발견", "문제", "해결"
        ]
        
        return any(indicator in first_sentence for indicator in hook_indicators)
    
    def _has_educational_content(self, script: str) -> bool:
        """교육적 내용 포함 확인"""
        educational_indicators = [
            "알고리즘", "전략", "원리", "방식", "로직",
            "학습", "분석", "데이터", "패턴", "개발",
            "코드", "프로그램", "시스템", "개선", "최적화"
        ]
        
        return any(indicator in script for indicator in educational_indicators)
    
    def _has_disclaimer(self, script: str) -> bool:
        """면책 고지 포함 확인"""
        disclaimer_phrases = [
            "투자 조언", "개발 경험", "실험적", "개인적",
            "교육 목적", "참고용", "개인 책임"
        ]
        
        return any(phrase in script for phrase in disclaimer_phrases)
    
    def _update_stats(self, content_format: str, cost: float):
        """생성 통계 업데이트"""
        self.generation_stats['total_generated'] += 1
        self.generation_stats['total_cost'] += cost
        
        if content_format == 'format_a':
            self.generation_stats['format_a_count'] += 1
        elif content_format == 'format_b':
            self.generation_stats['format_b_count'] += 1
        elif content_format == 'format_c':
            self.generation_stats['format_c_count'] += 1
    
    def get_generation_stats(self) -> Dict[str, Any]:
        """생성 통계 반환"""
        stats = self.generation_stats.copy()
        stats['claude_stats'] = self.claude.get_stats()
        return stats
    
    def get_recommended_format(self, trading_data: Dict[str, Any]) -> str:
        """거래 데이터를 기반으로 추천 포맷 결정"""
        daily_stats = trading_data.get('daily_stats', {})
        stories = trading_data.get('interesting_stories', [])
        
        total_profit_pct = daily_stats.get('total_profit_pct', 0)
        win_rate = daily_stats.get('win_rate', 0)
        
        # 큰 수익이 있으면 실적공개형
        if total_profit_pct > 3.0 and win_rate > 0.7:
            return 'format_a'
        
        # 큰 손실이나 연속 실패가 있으면 실패분석형
        elif total_profit_pct < -2.0 or win_rate < 0.3:
            return 'format_c'
        
        # 특별한 패턴이나 스토리가 있으면 실패분석형
        elif any(story['type'] in ['losing_streak', 'algorithm_behavior'] for story in stories):
            return 'format_c'
        
        # 기본은 안전한 교육형
        else:
            return 'format_b'


# 유틸리티 함수들
def load_script_from_file(file_path: str) -> Optional[ScriptData]:
    """파일에서 스크립트 데이터 로드"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return ScriptData(
            script=data['script'],
            titles=data['titles'],
            format_type=data['format_type'],
            estimated_duration=data['estimated_duration'],
            word_count=data['word_count'],
            safety_check=data['safety_check'],
            metadata=data['metadata']
        )
    except Exception:
        return None


def save_script_to_file(script_data: ScriptData, file_path: str) -> bool:
    """스크립트 데이터를 파일에 저장"""
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(script_data.to_dict(), f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    # 테스트 실행
    import asyncio
    from .claude_client import ClaudeClient
    
    async def test():
        # 설정 로드 (실제로는 config.yaml에서)
        config = {
            'content_formats': {
                'format_a': {'name': '실적공개형'},
                'format_b': {'name': '교육형'}, 
                'format_c': {'name': '실패분석형'}
            }
        }
        
        # 클라이언트 및 생성기 초기화
        claude_client = ClaudeClient()
        generator = ScriptGenerator(claude_client, config)
        
        # 더미 데이터
        dummy_trading_data = {
            'daily_stats': {
                'total_trades': 5,
                'winning_trades': 3,
                'total_profit_pct': 2.3,
                'win_rate': 0.6
            },
            'trades': [
                {'pair': 'BTCUSDT', 'profit_pct': 1.5, 'strategy': 'RSI Divergence'}
            ],
            'interesting_stories': [
                {'type': 'best_profit', 'story_hook': '오늘 BTC에서 1.5% 수익!'}
            ]
        }
        
        # 포맷 추천 테스트
        recommended_format = generator.get_recommended_format(dummy_trading_data)
        print(f"🎯 추천 포맷: {recommended_format}")
        
        # 스크립트 생성 테스트
        script_data = await generator.generate_script(
            trading_data=dummy_trading_data,
            content_format=recommended_format
        )
        
        print(f"✅ 스크립트 생성 성공!")
        print(f"📝 대본 길이: {script_data.word_count}자")
        print(f"⏱️ 예상 시간: {script_data.estimated_duration}초")
        print(f"🎬 제목 수: {len(script_data.titles)}개")
        print(f"🛡️ 안전성: {'통과' if script_data.safety_check['safe'] else '실패'}")
        print(f"📊 통계: {generator.get_generation_stats()}")
        
        # 대본 미리보기
        print(f"\n📄 대본 미리보기:\n{script_data.script[:200]}...")
        print(f"\n🏷️ 제목들:\n" + "\n".join(f"- {title}" for title in script_data.titles))
    
    # 실행
    asyncio.run(test())