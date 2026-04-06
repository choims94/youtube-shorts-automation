"""
PromptManager 테스트

프롬프트 로딩, 폴백, 캐시, 템플릿 변수 치환 등
핵심 기능의 100% 신뢰성을 검증합니다.

Author: 최팀장
Created: 2026-04-06
"""

import pytest
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).parent.parent))

from content_generation.prompt_manager import PromptManager


class TestPromptManagerFileLoading:
    """파일 기반 프롬프트 로딩 테스트"""

    def test_load_from_existing_prompts_dir(self):
        """실제 prompts/ 디렉토리에서 프롬프트 로드"""
        pm = PromptManager()

        # 기존 파일들이 정상 로드되는지 확인
        script_system = pm.get("script_system")
        assert len(script_system) > 0
        assert "투자" in script_system

    def test_load_all_prompt_files(self):
        """모든 프롬프트 파일이 정상 로드되는지 확인"""
        pm = PromptManager()

        expected_prompts = [
            "script_system",
            "format_a_script",
            "format_b_script",
            "format_c_script",
            "title_system",
            "title_user",
            "safety_system",
            "safety_user",
        ]

        for name in expected_prompts:
            prompt = pm.get(name)
            assert len(prompt) > 0, f"프롬프트 '{name}'이 비어있습니다"

    def test_file_takes_priority_over_fallback(self):
        """파일이 폴백보다 우선하는지 확인"""
        with TemporaryDirectory() as tmpdir:
            # 커스텀 프롬프트 파일 생성
            prompt_file = Path(tmpdir) / "title_system.txt"
            prompt_file.write_text("커스텀 제목 시스템 프롬프트", encoding="utf-8")

            pm = PromptManager(prompts_dir=tmpdir)
            result = pm.get("title_system")

            assert result == "커스텀 제목 시스템 프롬프트"


class TestPromptManagerFallback:
    """폴백 메커니즘 테스트"""

    def test_fallback_when_file_missing(self):
        """파일이 없을 때 폴백이 작동하는지 확인"""
        with TemporaryDirectory() as tmpdir:
            # 빈 디렉토리 사용
            pm = PromptManager(prompts_dir=tmpdir)

            # 폴백에 있는 프롬프트는 정상 반환
            result = pm.get("script_system")
            assert len(result) > 0
            assert "자동매매봇" in result

    def test_fallback_all_prompts_available(self):
        """모든 필수 프롬프트가 폴백으로 사용 가능한지 확인"""
        with TemporaryDirectory() as tmpdir:
            pm = PromptManager(prompts_dir=tmpdir)

            required = [
                "script_system",
                "title_system",
                "title_user",
                "safety_system",
                "safety_user",
                "format_a_script",
                "format_b_script",
                "format_c_script",
            ]

            for name in required:
                prompt = pm.get(name)
                assert len(prompt) > 0, f"폴백 프롬프트 '{name}'이 없습니다"

    def test_nonexistent_prompt_raises_keyerror(self):
        """존재하지 않는 프롬프트 요청 시 KeyError 발생"""
        with TemporaryDirectory() as tmpdir:
            pm = PromptManager(prompts_dir=tmpdir)

            with pytest.raises(KeyError, match="존재하지않는프롬프트"):
                pm.get("존재하지않는프롬프트")

    def test_fallback_when_dir_not_exists(self):
        """prompts 디렉토리가 없어도 폴백이 작동하는지 확인"""
        pm = PromptManager(prompts_dir="/nonexistent/path/prompts")
        result = pm.get("script_system")
        assert len(result) > 0


class TestPromptManagerTemplateVariables:
    """템플릿 변수 치환 테스트"""

    def test_title_user_with_script_variable(self):
        """title_user 프롬프트에 script 변수 치환"""
        pm = PromptManager()
        result = pm.get("title_user", script="테스트 대본 내용입니다")

        assert "테스트 대본 내용입니다" in result
        assert "{script}" not in result

    def test_safety_user_with_content_variable(self):
        """safety_user 프롬프트에 content 변수 치환"""
        pm = PromptManager()
        result = pm.get("safety_user", content="검토할 콘텐츠입니다")

        assert "검토할 콘텐츠입니다" in result
        assert "{content}" not in result

    def test_no_variables_returns_template_as_is(self):
        """변수 없이 호출하면 템플릿 그대로 반환"""
        pm = PromptManager()
        result = pm.get("script_system")

        # 시스템 프롬프트는 변수가 없으므로 그대로 반환
        assert len(result) > 0

    def test_invalid_variable_returns_template(self):
        """잘못된 변수명이 있어도 원본 템플릿을 반환"""
        with TemporaryDirectory() as tmpdir:
            prompt_file = Path(tmpdir) / "test_prompt.txt"
            prompt_file.write_text("안녕 {name}님", encoding="utf-8")

            pm = PromptManager(prompts_dir=tmpdir)
            # 잘못된 변수명 전달 → 원본 반환
            result = pm.get("test_prompt", wrong_var="값")
            assert "{name}" in result

    def test_template_with_custom_file(self):
        """커스텀 파일의 템플릿 변수 치환"""
        with TemporaryDirectory() as tmpdir:
            prompt_file = Path(tmpdir) / "greeting.txt"
            prompt_file.write_text("안녕하세요 {user}님, {topic}에 대해 알려드릴게요.", encoding="utf-8")

            pm = PromptManager(prompts_dir=tmpdir)
            result = pm.get("greeting", user="개발자", topic="RSI 전략")

            assert "개발자" in result
            assert "RSI 전략" in result


class TestPromptManagerCache:
    """캐시 기능 테스트"""

    def test_cache_works(self):
        """같은 프롬프트를 두 번 로드하면 캐시 사용"""
        pm = PromptManager()

        result1 = pm.get("script_system")
        result2 = pm.get("script_system")

        assert result1 == result2

    def test_reload_clears_specific_cache(self):
        """reload()로 특정 캐시 제거"""
        pm = PromptManager()

        pm.get("script_system")
        assert "script_system" in pm._cache

        pm.reload("script_system")
        assert "script_system" not in pm._cache

    def test_reload_all_clears_all_cache(self):
        """reload_all()로 전체 캐시 제거"""
        pm = PromptManager()

        pm.get("script_system")
        pm.get("title_system")
        assert len(pm._cache) >= 2

        pm.reload_all()
        assert len(pm._cache) == 0


class TestPromptManagerListAvailable:
    """사용 가능한 프롬프트 목록 테스트"""

    def test_list_includes_fallbacks_and_files(self):
        """폴백과 파일 모두 목록에 포함"""
        pm = PromptManager()
        available = pm.list_available()

        assert "script_system" in available
        assert "title_system" in available
        assert "format_a_script" in available

    def test_list_is_sorted(self):
        """목록이 정렬되어 있는지 확인"""
        pm = PromptManager()
        available = pm.list_available()

        assert available == sorted(available)


class TestPromptManagerIntegration:
    """통합 테스트 - 실제 프롬프트 파일과 폴백의 일관성"""

    def test_format_prompts_contain_required_elements(self):
        """포맷 프롬프트에 필수 요소가 포함되어 있는지 확인"""
        pm = PromptManager()

        for format_name in ["format_a_script", "format_b_script", "format_c_script"]:
            prompt = pm.get(format_name)
            # 모든 포맷에 구조 관련 키워드가 있어야 함
            assert "훅" in prompt or "구조" in prompt, f"{format_name}에 구조 정보 없음"

    def test_system_prompts_contain_safety_rules(self):
        """시스템 프롬프트에 안전 규칙이 포함되어 있는지 확인"""
        pm = PromptManager()
        script_system = pm.get("script_system")

        assert "투자" in script_system
        assert "금지" in script_system

    def test_safety_user_has_json_template(self):
        """안전 검토 프롬프트에 JSON 응답 형식이 있는지 확인"""
        pm = PromptManager()
        safety = pm.get("safety_user", content="테스트")

        assert "JSON" in safety
        assert "safe" in safety
        assert "risk_level" in safety

    def test_title_user_has_five_slots(self):
        """제목 프롬프트에 5개 슬롯이 있는지 확인"""
        pm = PromptManager()
        title = pm.get("title_user", script="테스트")

        assert "제목1" in title
        assert "제목5" in title


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
