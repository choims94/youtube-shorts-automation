"""
Claude API 클라이언트

Anthropic Claude API를 사용하여 YouTube Shorts용 대본을 생성하는 클라이언트입니다.
비용 효율적인 Sonnet/Haiku 모델을 적절히 조합하여 사용합니다.

Author: 최팀장 
Created: 2026-04-06
"""

import os
import logging
from typing import Dict, List, Optional, Any
import json
from anthropic import Anthropic, APIConnectionError, APITimeoutError, RateLimitError
from dataclasses import dataclass

from utils.retry import retry_with_backoff


@dataclass
class GenerationRequest:
    """AI 생성 요청 데이터"""
    prompt: str
    system_prompt: str = ""
    max_tokens: int = 2000
    temperature: float = 0.7
    model_type: str = "sonnet"  # 'sonnet' or 'haiku'
    
    
@dataclass
class GenerationResponse:
    """AI 생성 응답 데이터"""
    content: str
    model_used: str
    tokens_used: int
    cost_estimate: float
    metadata: Dict[str, Any]


class ClaudeClient:
    """Claude API 클라이언트"""

    def __init__(self, config: Dict[str, Any] = None):
        self.logger = logging.getLogger(self.__class__.__name__)

        # API 키 설정
        api_key = os.getenv('ANTHROPIC_API_KEY')
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY 환경변수가 설정되지 않았습니다.")

        self.client = Anthropic(api_key=api_key)

        # config에서 모델/비용 설정 로드 (config.yaml이 유일한 소스)
        claude_config = (config or {}).get('ai', {}).get('claude', {})

        if 'models' not in claude_config:
            raise ValueError(
                "config.yaml에 ai.claude.models 설정이 없습니다. "
                "models.sonnet과 models.haiku를 설정해주세요."
            )
        if 'costs' not in claude_config:
            raise ValueError(
                "config.yaml에 ai.claude.costs 설정이 없습니다. "
                "costs.sonnet과 costs.haiku를 설정해주세요."
            )

        self.models: Dict[str, str] = claude_config['models']
        self.costs: Dict[str, Dict[str, float]] = claude_config['costs']

        # 요청 통계
        self.stats: Dict[str, Any] = {
            'total_requests': 0,
            'total_cost': 0.0,
            'sonnet_requests': 0,
            'haiku_requests': 0,
        }
    
    def generate(self, request: GenerationRequest) -> GenerationResponse:
        """
        텍스트 생성

        Args:
            request: 생성 요청 데이터

        Returns:
            생성 응답 데이터
        """
        self.logger.info(f"{request.model_type} 모델로 텍스트 생성 중...")
        
        try:
            # 모델 선택
            model = self.models[request.model_type]
            
            # API 호출 (지수 백오프 재시도 포함)
            messages = [
                {"role": "user", "content": request.prompt}
            ]

            def _call_api():
                return self.client.messages.create(
                    model=model,
                    max_tokens=request.max_tokens,
                    temperature=request.temperature,
                    system=request.system_prompt,
                    messages=messages
                )

            response = retry_with_backoff(
                _call_api,
                max_retries=3,
                base_delay=2.0,
                retryable_exceptions=(APIConnectionError, APITimeoutError, RateLimitError),
            )
            
            # 응답 처리
            content = response.content[0].text
            tokens_input = response.usage.input_tokens
            tokens_output = response.usage.output_tokens
            
            # 비용 계산
            cost = self._calculate_cost(
                request.model_type, 
                tokens_input, 
                tokens_output
            )
            
            # 통계 업데이트
            self._update_stats(request.model_type, cost)
            
            self.logger.info(f"생성 완료 - 비용: ${cost:.4f}, 토큰: {tokens_input + tokens_output}")
            
            return GenerationResponse(
                content=content,
                model_used=model,
                tokens_used=tokens_input + tokens_output,
                cost_estimate=cost,
                metadata={
                    'input_tokens': tokens_input,
                    'output_tokens': tokens_output,
                    'temperature': request.temperature
                }
            )
            
        except Exception as e:
            self.logger.error(f"텍스트 생성 실패: {e}")
            raise
    
    def generate_script(self,
                            trading_data: Dict[str, Any],
                            content_format: str,
                            system_prompt: str) -> GenerationResponse:
        """
        YouTube Shorts 대본 생성 (특화 메서드)
        
        Args:
            trading_data: 자동매매봇 거래 데이터
            content_format: 콘텐츠 포맷 (format_a/b/c)
            system_prompt: 시스템 프롬프트
            
        Returns:
            생성된 대본 응답
        """
        # 거래 데이터를 프롬프트에 적합한 형태로 변환
        data_summary = self._format_trading_data_for_prompt(trading_data)
        
        # 포맷별 프롬프트 템플릿
        format_prompts = {
            'format_a': self._get_format_a_prompt(),
            'format_b': self._get_format_b_prompt(), 
            'format_c': self._get_format_c_prompt()
        }
        
        base_prompt = format_prompts.get(content_format, format_prompts['format_b'])
        
        # 최종 프롬프트 구성
        final_prompt = f"""
{base_prompt}

실제 거래 데이터:
{data_summary}

위 데이터를 바탕으로 YouTube Shorts용 대본을 작성해주세요.
"""
        
        request = GenerationRequest(
            prompt=final_prompt,
            system_prompt=system_prompt,
            max_tokens=1500,
            temperature=0.7,
            model_type="sonnet"  # 창작적 작업이므로 Sonnet 사용
        )
        
        return self.generate(request)

    def generate_titles(self, script: str) -> List[str]:
        """
        영상 제목 생성 (Haiku 사용 - 비용 절약)
        
        Args:
            script: 영상 대본
            
        Returns:
            제목 후보 5개
        """
        prompt = f"""
다음 YouTube Shorts 대본에 적합한 제목을 5개 생성해주세요.

대본:
{script[:500]}...

요구사항:
1. 한국어로 작성
2. 40-60자 길이
3. 클릭유도 요소 포함 (적당한 수준)
4. 법적으로 안전한 표현
5. "투자조언" 뉘앙스 절대 금지

제목1:
제목2:
제목3:
제목4:
제목5:
"""
        
        request = GenerationRequest(
            prompt=prompt,
            system_prompt="당신은 유튜브 제목 전문가입니다. 클릭률을 높이면서도 법적으로 안전한 제목을 만들어주세요.",
            max_tokens=500,
            temperature=0.8,
            model_type="haiku"  # 간단한 작업이므로 Haiku 사용
        )
        
        response = self.generate(request)

        # 제목 파싱
        titles = []
        lines = response.content.strip().split('\n')
        for line in lines:
            if line.startswith('제목'):
                title = line.split(':', 1)[1].strip()
                if title:
                    titles.append(title)
        
        return titles[:5]  # 최대 5개
    
    def safety_check(self, content: str) -> Dict[str, Any]:
        """
        법적 안전성 검토 (Haiku 사용)
        
        Args:
            content: 검토할 콘텐츠
            
        Returns:
            안전성 검토 결과
        """
        prompt = f"""
다음 YouTube Shorts 콘텐츠를 한국의 투자자문업법 관점에서 검토해주세요.

콘텐츠:
{content}

검토 항목:
1. 투자 권유 표현 포함 여부
2. 수익 보장 표현 포함 여부  
3. 구체적 매매 시점 제시 여부
4. 법적 위험도 (낮음/보통/높음)
5. 수정 권장사항

JSON 형태로 답변해주세요:
{{
    "safe": true/false,
    "risk_level": "낮음/보통/높음",
    "issues_found": ["발견된 문제점들"],
    "recommendations": ["수정 권장사항들"]
}}
"""
        
        request = GenerationRequest(
            prompt=prompt,
            system_prompt="당신은 금융 콘텐츠 법무 검토 전문가입니다. 한국의 자본시장법과 투자자문업법을 기준으로 엄격하게 검토해주세요.",
            max_tokens=800,
            temperature=0.3,  # 일관성 있는 검토를 위해 낮은 temperature
            model_type="haiku"
        )
        
        response = self.generate(request)

        try:
            # JSON 파싱 시도
            result = json.loads(response.content.strip())
            return result
        except json.JSONDecodeError:
            # JSON 파싱 실패시 기본 응답
            return {
                "safe": False,
                "risk_level": "높음", 
                "issues_found": ["JSON 파싱 실패 - 수동 검토 필요"],
                "recommendations": ["전문가 검토 권장"]
            }
    
    def _format_trading_data_for_prompt(self, trading_data: Dict[str, Any]) -> str:
        """거래 데이터를 프롬프트용으로 포맷팅"""
        if not trading_data:
            return "거래 데이터 없음"
        
        daily_stats = trading_data.get('daily_stats', {})
        trades = trading_data.get('trades', [])
        stories = trading_data.get('interesting_stories', [])
        
        summary = f"""
오늘의 거래 요약:
- 총 거래 수: {daily_stats.get('total_trades', 0)}회
- 성공 거래: {daily_stats.get('winning_trades', 0)}회
- 실패 거래: {daily_stats.get('losing_trades', 0)}회
- 총 수익: ${daily_stats.get('total_profit', 0):.2f}
- 수익률: {daily_stats.get('total_profit_pct', 0):.2f}%
- 승률: {daily_stats.get('win_rate', 0)*100:.1f}%

주요 거래:
"""
        
        # 주요 거래 3개만 포함
        for i, trade in enumerate(trades[:3]):
            summary += f"- {trade['pair']}: {trade['profit_pct']:.2f}% ({trade['strategy']})\n"
        
        # 흥미로운 스토리 포함
        if stories:
            summary += "\n흥미로운 포인트:\n"
            for story in stories[:2]:  # 최대 2개
                summary += f"- {story.get('story_hook', '')}\n"
        
        return summary
    
    def _get_format_a_prompt(self) -> str:
        """포맷A (실적공개형) 프롬프트"""
        return """
당신은 자동매매봇 개발자입니다. 실제 거래 결과를 솔직하고 흥미롭게 공유하는 YouTube Shorts 대본을 작성해주세요.

스타일:
- 친근하고 솔직한 톤
- "어? 오늘 봇이..." 같은 자연스러운 시작
- 수익뿐만 아니라 손실도 솔직하게 공유
- 기술적 설명 포함

구조 (총 45-60초):
1. 훅 (0-3초): 오늘의 결과 미리보기
2. 전개 (3-45초): 실제 거래 분석
3. 마무리 (45-60초): 교훈 + 면책고지

반드시 포함:
- "투자 조언이 아닌 개발 경험 공유입니다"
- 구체적 수치는 정확히
- 실패 시에도 배운 점 강조
"""

    def _get_format_b_prompt(self) -> str:
        """포맷B (교육/기술공유형) 프롬프트"""
        return """
당신은 자동매매 알고리즘 개발자입니다. 기술적 깊이가 있는 교육 콘텐츠로 YouTube Shorts 대본을 작성해주세요.

스타일:
- 교육적이고 전문적인 톤
- "오늘은 RSI 전략에 대해..." 같은 시작
- 기술적 원리 설명
- 코드나 로직 언급

구조 (총 45-60초):
1. 훅 (0-3초): 기술적 질문 제기
2. 전개 (3-45초): 알고리즘 원리 설명
3. 마무리 (45-60초): 한계점 + 면책고지

반드시 포함:
- "교육 목적의 기술 공유입니다"
- 알고리즘 작동 원리
- 한계점과 리스크 언급
- 실험적 성격 강조
"""

    def _get_format_c_prompt(self) -> str:
        """포맷C (실패분석형) 프롬프트"""
        return """
당신은 정직한 개발자입니다. 실패와 버그를 솔직하게 공유하며 배움을 얻는 YouTube Shorts 대본을 작성해주세요.

스타일:
- 솔직하고 겸손한 톤
- "아... 오늘 망했네요" 같은 시작
- 실패 원인 분석
- 개선 계획 공유

구조 (총 45-60초):
1. 훅 (0-3초): 실패 고백
2. 전개 (3-45초): 원인 분석 + 디버깅 과정
3. 마무리 (45-60초): 개선 계획 + 면책고지

반드시 포함:
- "실패도 배움의 과정입니다"
- 구체적 실패 원인
- 다음 개선 방향
- 실험적 프로젝트임을 강조
"""

    def _calculate_cost(self, model_type: str, input_tokens: int, output_tokens: int) -> float:
        """비용 계산"""
        costs = self.costs[model_type]
        
        input_cost = (input_tokens / 1_000_000) * costs['input']
        output_cost = (output_tokens / 1_000_000) * costs['output']
        
        return input_cost + output_cost
    
    def _update_stats(self, model_type: str, cost: float):
        """통계 업데이트"""
        self.stats['total_requests'] += 1
        self.stats['total_cost'] += cost
        self.stats[f'{model_type}_requests'] += 1
    
    def test_connection(self) -> bool:
        """API 연결 테스트"""
        try:
            request = GenerationRequest(
                prompt="안녕하세요",
                system_prompt="간단히 한국어로 인사해주세요.",
                max_tokens=50,
                temperature=0.3,
                model_type="haiku"  # 저렴한 모델로 테스트
            )
            
            response = self.generate(request)
            
            if response.content and len(response.content) > 0:
                self.logger.info("Claude API 연결 테스트 성공")
                return True
            else:
                self.logger.error("Claude API 응답이 비어있음")
                return False
                
        except Exception as e:
            self.logger.error(f"Claude API 연결 테스트 실패: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """사용 통계 반환"""
        return self.stats.copy()


if __name__ == "__main__":
    import yaml

    # config.yaml 로드
    with open('config/config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    client = ClaudeClient(config)

    # 연결 테스트
    if client.test_connection():
        print("연결 테스트 성공")

    # 더미 데이터로 대본 생성 테스트
    dummy_data = {
        'daily_stats': {
            'total_trades': 3,
            'winning_trades': 2,
            'total_profit': 45.5,
            'total_profit_pct': 2.1
        },
        'trades': [
            {'pair': 'BTCUSDT', 'profit_pct': 1.5, 'strategy': 'RSI'}
        ]
    }

    response = client.generate_script(
        trading_data=dummy_data,
        content_format='format_b',
        system_prompt="교육용 콘텐츠를 만드는 개발자입니다."
    )

    print(f"대본 생성 성공 (${response.cost_estimate:.4f})")
    print(f"대본: {response.content[:200]}...")
    print(f"사용 통계: {client.get_stats()}")