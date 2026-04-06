"""
프롬프트 매니저

프롬프트를 파일에서 로드하고, 파일이 없을 경우 하드코딩된 폴백을 사용하는
안전한 프롬프트 관리 시스템입니다.

Author: 최팀장
Created: 2026-04-06
"""

import logging
from pathlib import Path
from typing import Dict, Optional


class PromptManager:
    """파일 기반 프롬프트 매니저 (폴백 포함)"""

    def __init__(self, prompts_dir: Optional[str] = None):
        self.logger = logging.getLogger(self.__class__.__name__)

        if prompts_dir:
            self._prompts_dir = Path(prompts_dir)
        else:
            # 프로젝트 루트의 prompts/ 디렉토리를 기본값으로 사용
            self._prompts_dir = Path(__file__).parent.parent / "prompts"

        self._cache: Dict[str, str] = {}
        self._fallbacks: Dict[str, str] = _build_fallbacks()

        self.logger.info(f"PromptManager 초기화 완료 (디렉토리: {self._prompts_dir})")

    def get(self, name: str, **kwargs: str) -> str:
        """
        프롬프트 로드. 파일 우선, 실패 시 폴백 사용.

        Args:
            name: 프롬프트 이름 (파일명에서 .txt 제외)
            **kwargs: 템플릿 변수 (예: script="...", content="...")

        Returns:
            렌더링된 프롬프트 문자열
        """
        template = self._load(name)

        if kwargs:
            try:
                template = template.format(**kwargs)
            except KeyError as e:
                self.logger.warning(f"프롬프트 '{name}'에서 변수 치환 실패: {e}")
            except ValueError as e:
                # 형식 문자열 파싱 오류 (예: unmatched '{')
                self.logger.warning(f"프롬프트 '{name}' 형식 오류: {e}")

        return template

    def reload(self, name: str) -> None:
        """캐시에서 특정 프롬프트를 제거하여 다음 로드 시 파일에서 다시 읽도록 함"""
        self._cache.pop(name, None)

    def reload_all(self) -> None:
        """모든 캐시 제거"""
        self._cache.clear()

    def list_available(self) -> list[str]:
        """사용 가능한 프롬프트 이름 목록 반환"""
        names = set(self._fallbacks.keys())

        if self._prompts_dir.exists():
            for file_path in self._prompts_dir.glob("*.txt"):
                names.add(file_path.stem)

        return sorted(names)

    def _load(self, name: str) -> str:
        """프롬프트 로드 (캐시 → 파일 → 폴백)"""
        if name in self._cache:
            return self._cache[name]

        # 파일에서 로드 시도
        file_path = self._prompts_dir / f"{name}.txt"
        try:
            content = file_path.read_text(encoding="utf-8").strip()
            if content:
                self._cache[name] = content
                self.logger.debug(f"프롬프트 '{name}' 파일에서 로드 완료")
                return content
        except FileNotFoundError:
            self.logger.debug(f"프롬프트 파일 없음: {file_path}, 폴백 사용")
        except OSError as e:
            self.logger.warning(f"프롬프트 파일 읽기 실패: {file_path} - {e}")

        # 폴백 사용
        if name in self._fallbacks:
            self.logger.debug(f"프롬프트 '{name}' 폴백 사용")
            return self._fallbacks[name]

        raise KeyError(f"프롬프트 '{name}'을 찾을 수 없습니다 (파일/폴백 모두 없음)")


def _build_fallbacks() -> Dict[str, str]:
    """하드코딩된 폴백 프롬프트 딕셔너리 생성"""
    return {
        # === 시스템 프롬프트 ===
        "script_system": (
            "당신은 자동매매봇 개발자이자 YouTube 쇼츠 콘텐츠 크리에이터입니다.\n\n"
            "핵심 원칙:\n"
            "1. 투자 조언 절대 금지 - 순수한 개발 경험 공유\n"
            "2. 솔직하고 자연스러운 톤 - 실패도 포함\n"
            "3. 교육적 가치 필수 - 시청자가 배울 수 있는 내용\n"
            "4. 법적 안전성 최우선 - 모든 표현 신중히\n\n"
            "한국어 자연스러운 표현:\n"
            '- "어? 오늘 봇이 좀 이상한데요?"\n'
            '- "아 이거 왜 이렇게 나왔지?"\n'
            '- "개발하면서 배운 점은..."\n'
            '- "다음번엔 이렇게 개선해보려고요"\n\n'
            "금지 표현:\n"
            "- 투자 추천, 매수/매도 시점 제시\n"
            '- 수익 보장, "무조건" 같은 확정적 표현\n'
            "- 과도한 수익률 강조\n"
            "- 따라하라는 지시\n\n"
            "필수 포함:\n"
            "- 실험적/개인적 프로젝트임을 명시\n"
            "- 교육 목적 또는 개발 경험 공유임을 강조\n"
            "- 투자 결정은 개인 책임임을 언급"
        ),
        "title_system": (
            "당신은 유튜브 제목 전문가입니다. "
            "클릭률을 높이면서도 법적으로 안전한 제목을 만들어주세요."
        ),
        "safety_system": (
            "당신은 금융 콘텐츠 법무 검토 전문가입니다. "
            "한국의 자본시장법과 투자자문업법을 기준으로 엄격하게 검토해주세요."
        ),
        # === 사용자 프롬프트 템플릿 ===
        "title_user": (
            "다음 YouTube Shorts 대본에 적합한 제목을 5개 생성해주세요.\n\n"
            "대본:\n{script}...\n\n"
            "요구사항:\n"
            "1. 한국어로 작성\n"
            "2. 40-60자 길이\n"
            "3. 클릭유도 요소 포함 (적당한 수준)\n"
            "4. 법적으로 안전한 표현\n"
            '5. "투자조언" 뉘앙스 절대 금지\n\n'
            "제목1:\n제목2:\n제목3:\n제목4:\n제목5:"
        ),
        "safety_user": (
            "다음 YouTube Shorts 콘텐츠를 한국의 투자자문업법 관점에서 검토해주세요.\n\n"
            "콘텐츠:\n{content}\n\n"
            "검토 항목:\n"
            "1. 투자 권유 표현 포함 여부\n"
            "2. 수익 보장 표현 포함 여부\n"
            "3. 구체적 매매 시점 제시 여부\n"
            "4. 법적 위험도 (낮음/보통/높음)\n"
            "5. 수정 권장사항\n\n"
            "JSON 형태로 답변해주세요:\n"
            '{{\n'
            '    "safe": true/false,\n'
            '    "risk_level": "낮음/보통/높음",\n'
            '    "issues_found": ["발견된 문제점들"],\n'
            '    "recommendations": ["수정 권장사항들"]\n'
            '}}'
        ),
        # === 포맷별 프롬프트 ===
        "format_a_script": (
            "당신은 자동매매봇 개발자입니다. "
            "실제 거래 결과를 솔직하고 흥미롭게 공유하는 YouTube Shorts 대본을 작성해주세요.\n\n"
            "스타일:\n"
            "- 친근하고 솔직한 톤\n"
            '- "어? 오늘 봇이..." 같은 자연스러운 시작\n'
            "- 수익뿐만 아니라 손실도 솔직하게 공유\n"
            "- 기술적 설명 포함\n\n"
            "구조 (총 45-60초):\n"
            "1. 훅 (0-3초): 오늘의 결과 미리보기\n"
            "2. 전개 (3-45초): 실제 거래 분석\n"
            "3. 마무리 (45-60초): 교훈 + 면책고지\n\n"
            "반드시 포함:\n"
            '- "투자 조언이 아닌 개발 경험 공유입니다"\n'
            "- 구체적 수치는 정확히\n"
            "- 실패 시에도 배운 점 강조"
        ),
        "format_b_script": (
            "당신은 자동매매 알고리즘 개발자입니다. "
            "기술적 깊이가 있는 교육 콘텐츠로 YouTube Shorts 대본을 작성해주세요.\n\n"
            "스타일:\n"
            "- 교육적이고 전문적인 톤\n"
            '- "오늘은 RSI 전략에 대해..." 같은 시작\n'
            "- 기술적 원리 설명\n"
            "- 코드나 로직 언급\n\n"
            "구조 (총 45-60초):\n"
            "1. 훅 (0-3초): 기술적 질문 제기\n"
            "2. 전개 (3-45초): 알고리즘 원리 설명\n"
            "3. 마무리 (45-60초): 한계점 + 면책고지\n\n"
            "반드시 포함:\n"
            '- "교육 목적의 기술 공유입니다"\n'
            "- 알고리즘 작동 원리\n"
            "- 한계점과 리스크 언급\n"
            "- 실험적 성격 강조"
        ),
        "format_c_script": (
            "당신은 정직한 개발자입니다. "
            "실패와 버그를 솔직하게 공유하며 배움을 얻는 YouTube Shorts 대본을 작성해주세요.\n\n"
            "스타일:\n"
            "- 솔직하고 겸손한 톤\n"
            '- "아... 오늘 망했네요" 같은 시작\n'
            "- 실패 원인 분석\n"
            "- 개선 계획 공유\n\n"
            "구조 (총 45-60초):\n"
            "1. 훅 (0-3초): 실패 고백\n"
            "2. 전개 (3-45초): 원인 분석 + 디버깅 과정\n"
            "3. 마무리 (45-60초): 개선 계획 + 면책고지\n\n"
            "반드시 포함:\n"
            '- "실패도 배움의 과정입니다"\n'
            "- 구체적 실패 원인\n"
            "- 다음 개선 방향\n"
            "- 실험적 프로젝트임을 강조"
        ),
    }
