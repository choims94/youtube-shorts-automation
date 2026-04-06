"""
인간 최종 검수 체크리스트 시스템

7항목 품질 검증 시스템:
- 자동 검증 4개: 길이, 해상도, 면책고지, 금지표현
- 인간 검수 3개: 음성싱크, 교육적가치, 클릭베이트수준

모든 항목 통과 시에만 업로드 승인됩니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
import json
from rich.console import Console
from utils.video_info_cache import get_cached_video, VideoInfoCache
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table


@dataclass
class CheckResult:
    """개별 체크 결과"""
    item: str
    passed: bool
    details: str
    auto_fixable: bool = False
    fix_suggestion: str = ""


@dataclass
class ReviewResult:
    """전체 검수 결과"""
    passed: bool
    auto_checks: List[CheckResult]
    human_checks: List[CheckResult]
    failed_checks: List[str]
    score: float  # 0.0 ~ 1.0
    recommendations: List[str]
    timestamp: datetime


class HumanReviewChecklist:
    """인간 최종 검수 체크리스트"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        self.console = Console()
        
        # 체크리스트 설정
        self.checklist_config = config.get('quality_checklist', {})
        
        # 통계 추적
        self.review_stats = {
            'total_reviews': 0,
            'passed_reviews': 0,
            'failed_reviews': 0,
            'common_failures': {},
            'avg_score': 0.0
        }
        
        # 금지 표현 목록 (설정에서 로드)
        self.forbidden_expressions = self._load_forbidden_expressions()
        
        # 필수 법적 문구
        self.required_disclaimers = [
            "투자 조언이 아닌",
            "개발 경험 공유",
            "교육 목적",
            "개인적 실험"
        ]
    
    def run_full_review(self, 
                       video_path: str,
                       script_data: Dict[str, Any]) -> ReviewResult:
        """
        전체 검수 프로세스 실행
        
        Args:
            video_path: 영상 파일 경로
            script_data: 스크립트 데이터
            
        Returns:
            검수 결과
        """
        self.logger.info(f"품질 검수 시작: {video_path}")
        
        try:
            # 1. 자동 검증 (4개 항목)
            auto_checks = self.run_auto_checks(video_path, script_data)
            
            # 2. 자동 검증 실패시 중단
            auto_passed = all(check.passed for check in auto_checks)
            if not auto_passed:
                failed = [check.item for check in auto_checks if not check.passed]
                self.console.print(f"[red]❌ 자동 검증 실패: {', '.join(failed)}[/red]")
                return self._create_failed_result(auto_checks, [], failed)
            
            self.console.print("[green]✅ 자동 검증 통과[/green]")
            
            # 3. 인간 검수 (3개 항목)
            human_checks = self.run_human_checks(video_path, script_data)
            
            # 4. 최종 결과 생성
            all_checks = auto_checks + human_checks
            passed = all(check.passed for check in all_checks)
            failed_checks = [check.item for check in all_checks if not check.passed]
            
            result = ReviewResult(
                passed=passed,
                auto_checks=auto_checks,
                human_checks=human_checks,
                failed_checks=failed_checks,
                score=self._calculate_score(all_checks),
                recommendations=self._generate_recommendations(all_checks),
                timestamp=datetime.now()
            )
            
            # 5. 통계 업데이트
            self._update_stats(result)
            
            # 6. 결과 출력
            self._display_review_result(result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"품질 검수 실패: {e}")
            raise
    
    def run_auto_checks(self, 
                       video_path: str,
                       script_data: Dict[str, Any]) -> List[CheckResult]:
        """자동 검증 4개 항목 실행 (VideoInfoCache로 1회만 로드)"""
        checks = []
        
        # 영상 메타데이터를 한 번만 로드
        video_cache = get_cached_video(video_path)
        
        # 1. 영상 길이 체크 (30-90초)
        checks.append(self._check_video_length(video_cache))
        
        # 2. 해상도 체크 (1080x1920)
        checks.append(self._check_video_resolution(video_cache))
        
        # 3. 면책 고지 포함 여부
        checks.append(self._check_legal_disclaimer(script_data))
        
        # 4. 금지 표현 탐지
        checks.append(self._check_forbidden_expressions(script_data))
        
        return checks
    
    def run_human_checks(self, 
                        video_path: str,
                        script_data: Dict[str, Any]) -> List[CheckResult]:
        """인간 검수 3개 항목 실행"""
        checks = []
        
        self.console.print("\n[bold yellow]👨‍💻 인간 검수 단계[/bold yellow]")
        self.console.print("영상을 재생하여 다음 항목들을 확인해주세요.")
        
        # 영상 정보 표시
        self._display_video_info(video_path, script_data)
        
        # 1. 음성-영상 싱크 확인
        checks.append(self._check_audio_video_sync(video_path))
        
        # 2. 교육적 가치 확인
        checks.append(self._check_educational_value(script_data))
        
        # 3. 클릭베이트 수준 확인
        checks.append(self._check_clickbait_level(script_data))
        
        return checks
    
    # ===========================================
    # 자동 검증 메서드들 (4개)
    # ===========================================
    
    def _check_video_length(self, video_cache: 'VideoInfoCache') -> CheckResult:
        """영상 길이 검증 (30-90초)"""
        try:
            duration = video_cache.duration
            
            min_duration = self.checklist_config.get('auto_checks', {}).get('video_length', {}).get('min_seconds', 30)
            max_duration = self.checklist_config.get('auto_checks', {}).get('video_length', {}).get('max_seconds', 90)
            
            passed = min_duration <= duration <= max_duration
            
            if passed:
                details = f"영상 길이 적절: {duration:.1f}초"
            else:
                details = f"영상 길이 부적절: {duration:.1f}초 (허용범위: {min_duration}-{max_duration}초)"
            
            return CheckResult(
                item="영상 길이",
                passed=passed,
                details=details,
                auto_fixable=False,
                fix_suggestion="영상을 재편집하여 30-90초 범위로 조정하세요."
            )
            
        except Exception as e:
            return CheckResult(
                item="영상 길이",
                passed=False,
                details=f"영상 길이 확인 실패: {e}",
                auto_fixable=False
            )
    
    def _check_video_resolution(self, video_cache: 'VideoInfoCache') -> CheckResult:
        """해상도 검증 (1080x1920, 9:16 비율)"""
        try:
            width, height = video_cache.resolution
            
            required_width = 1080
            required_height = 1920
            
            # 정확한 해상도 확인
            correct_resolution = (width == required_width and height == required_height)
            
            # 종횡비 확인 (9:16)
            aspect_ratio = width / height
            correct_ratio = abs(aspect_ratio - (9/16)) < 0.01
            
            passed = correct_resolution and correct_ratio
            
            if passed:
                details = f"해상도 적절: {width}x{height} (9:16)"
            else:
                details = f"해상도 부적절: {width}x{height} (요구: {required_width}x{required_height})"
            
            return CheckResult(
                item="영상 해상도",
                passed=passed,
                details=details,
                auto_fixable=True,
                fix_suggestion="영상을 1080x1920 (9:16 비율)로 재인코딩하세요."
            )
            
        except Exception as e:
            return CheckResult(
                item="영상 해상도",
                passed=False,
                details=f"해상도 확인 실패: {e}",
                auto_fixable=False
            )
    
    def _check_legal_disclaimer(self, script_data: Dict[str, Any]) -> CheckResult:
        """면책 고지 포함 여부 확인"""
        script = script_data.get('script', '')
        
        # 필수 면책 문구 중 하나 이상 포함 확인
        found_disclaimers = []
        for disclaimer in self.required_disclaimers:
            if disclaimer in script:
                found_disclaimers.append(disclaimer)
        
        passed = len(found_disclaimers) > 0
        
        if passed:
            details = f"면책 고지 포함: {', '.join(found_disclaimers)}"
        else:
            details = "면책 고지 누락"
        
        return CheckResult(
            item="법적 면책 고지",
            passed=passed,
            details=details,
            auto_fixable=True,
            fix_suggestion=f"다음 중 하나를 스크립트에 추가하세요: {', '.join(self.required_disclaimers)}"
        )
    
    def _check_forbidden_expressions(self, script_data: Dict[str, Any]) -> CheckResult:
        """금지 표현 탐지"""
        script = script_data.get('script', '')
        titles = script_data.get('titles', [])
        
        # 스크립트와 제목에서 금지 표현 검색
        all_text = script + ' ' + ' '.join(titles)
        
        found_forbidden = []
        for expression in self.forbidden_expressions:
            if expression in all_text:
                found_forbidden.append(expression)
        
        passed = len(found_forbidden) == 0
        
        if passed:
            details = "금지 표현 없음"
        else:
            details = f"금지 표현 발견: {', '.join(found_forbidden)}"
        
        return CheckResult(
            item="투자 권유 표현 금지",
            passed=passed,
            details=details,
            auto_fixable=True,
            fix_suggestion="발견된 금지 표현을 중립적 표현으로 수정하세요."
        )
    
    # ===========================================
    # 인간 검수 메서드들 (3개)
    # ===========================================
    
    def _check_audio_video_sync(self, video_path: str) -> CheckResult:
        """음성-영상 싱크 확인 (인간 판단)"""
        self.console.print("\n[bold blue]🎵 음성-영상 싱크 검사[/bold blue]")
        
        # 영상 재생 안내
        self.console.print(f"영상 파일: {video_path}")
        self.console.print("영상을 재생하여 음성과 영상이 동기화되어 있는지 확인해주세요.")
        self.console.print("허용 오차: ±200ms 이내")
        
        # 사용자 입력
        sync_ok = Confirm.ask("음성과 영상이 정확히 동기화되어 있나요?")
        
        if not sync_ok:
            # 추가 정보 수집
            sync_issue = Prompt.ask(
                "동기화 문제",
                choices=["음성이_앞섬", "음성이_늦음", "중간에_틀어짐", "기타"],
                default="음성이_늦음"
            )
        else:
            sync_issue = None
        
        details = "음성-영상 동기화 양호" if sync_ok else f"동기화 문제: {sync_issue}"
        
        return CheckResult(
            item="음성-영상 싱크",
            passed=sync_ok,
            details=details,
            auto_fixable=True,
            fix_suggestion="MoviePy 렌더링 옵션을 조정하거나 오디오 오프셋을 수정하세요."
        )
    
    def _check_educational_value(self, script_data: Dict[str, Any]) -> CheckResult:
        """교육적 가치 포함 여부 확인 (인간 판단)"""
        self.console.print("\n[bold blue]📚 교육적 가치 검사[/bold blue]")
        
        script = script_data.get('script', '')
        
        # 스크립트 일부 표시
        self.console.print(f"[dim]스크립트 미리보기:[/dim]\n{script[:300]}...")
        
        self.console.print("\n다음 중 하나 이상 포함되어 있나요?")
        self.console.print("• 기술적 설명 (알고리즘, 코딩 등)")
        self.console.print("• 개발 과정 공유")
        self.console.print("• 실험 결과 분석")
        self.console.print("• 문제 해결 과정")
        
        has_educational_value = Confirm.ask("교육적 가치가 포함되어 있나요?")
        
        if has_educational_value:
            # 교육적 요소 구체화
            edu_type = Prompt.ask(
                "주요 교육적 요소",
                choices=["기술설명", "개발과정", "실험결과", "문제해결", "기타"],
                default="기술설명"
            )
            details = f"교육적 가치 포함: {edu_type}"
        else:
            details = "교육적 가치 부족 - 단순 수익률 공유에 그침"
        
        return CheckResult(
            item="교육적 가치 포함",
            passed=has_educational_value,
            details=details,
            auto_fixable=True,
            fix_suggestion="기술적 설명이나 개발 과정을 추가하여 교육적 가치를 높이세요."
        )
    
    def _check_clickbait_level(self, script_data: Dict[str, Any]) -> CheckResult:
        """클릭베이트 수준 적절성 확인 (인간 판단)"""
        self.console.print("\n[bold blue]🎯 제목 클릭베이트 수준 검사[/bold blue]")
        
        titles = script_data.get('titles', [])
        
        # 제목들 표시
        title_table = Table(title="생성된 제목들")
        title_table.add_column("번호", width=4)
        title_table.add_column("제목", width=60)
        
        for i, title in enumerate(titles[:5], 1):
            title_table.add_row(str(i), title)
        
        self.console.print(title_table)
        
        self.console.print("\n클릭베이트 수준 기준:")
        self.console.print("• [green]적절[/green]: 흥미롭지만 과장 없음")
        self.console.print("• [yellow]보통[/yellow]: 약간의 과장, 허용 범위")  
        self.console.print("• [red]과도[/red]: 심한 과장, YouTube 정책 위반 가능")
        
        clickbait_level = Prompt.ask(
            "제목들의 클릭베이트 수준은?",
            choices=["적절", "보통", "과도"],
            default="적절"
        )
        
        passed = clickbait_level in ["적절", "보통"]
        
        if passed:
            details = f"클릭베이트 수준 {clickbait_level} - 사용 가능"
        else:
            details = f"클릭베이트 수준 과도 - 제목 수정 필요"
        
        return CheckResult(
            item="적절한 제목 수준",
            passed=passed,
            details=details,
            auto_fixable=True,
            fix_suggestion="더 중립적이고 사실적인 표현으로 제목을 수정하세요."
        )
    
    # ===========================================
    # 헬퍼 메서드들
    # ===========================================
    
    def _display_video_info(self, video_path: str, script_data: Dict[str, Any]):
        """영상 정보 표시 (캐시 활용)"""
        try:
            video_cache = get_cached_video(video_path)
            meta = video_cache.metadata
            if not meta.is_loaded or meta.load_error:
                self.console.print(f"[red]영상 정보 로드 실패: {meta.load_error}[/red]")
                return
            
            duration = meta.duration
            width, height = meta.width, meta.height
            fps = meta.fps
        except Exception as e:
            self.console.print(f"[red]영상 정보 로드 실패: {e}[/red]")
            return
        
        info_table = Table(title="영상 정보")
        info_table.add_column("항목", width=15)
        info_table.add_column("값", width=30)
        
        info_table.add_row("파일 경로", str(Path(video_path).name))
        info_table.add_row("길이", f"{duration:.1f}초")
        info_table.add_row("해상도", f"{width}x{height}")
        info_table.add_row("FPS", f"{fps:.1f}")
        info_table.add_row("포맷", script_data.get('format_type', 'Unknown'))
        info_table.add_row("예상 시청시간", f"{script_data.get('estimated_duration', 0)}초")
        
        self.console.print(info_table)
    
    def _display_review_result(self, result: ReviewResult):
        """검수 결과 표시"""
        if result.passed:
            self.console.print("[bold green]🎉 품질 검수 통과! 업로드 승인됨[/bold green]")
        else:
            self.console.print("[bold red]❌ 품질 검수 실패 - 업로드 거부[/bold red]")
        
        # 결과 테이블
        result_table = Table(title="검수 결과 상세")
        result_table.add_column("구분", width=15)
        result_table.add_column("항목", width=20)
        result_table.add_column("결과", width=10)
        result_table.add_column("상세", width=40)
        
        # 자동 검증 결과
        for check in result.auto_checks:
            status = "✅ 통과" if check.passed else "❌ 실패"
            result_table.add_row("자동 검증", check.item, status, check.details)
        
        # 인간 검수 결과  
        for check in result.human_checks:
            status = "✅ 통과" if check.passed else "❌ 실패"
            result_table.add_row("인간 검수", check.item, status, check.details)
        
        self.console.print(result_table)
        
        # 점수 및 권장사항
        self.console.print(f"\n[bold]종합 점수: {result.score*100:.1f}/100[/bold]")
        
        if result.recommendations:
            self.console.print("\n[yellow]📋 개선 권장사항:[/yellow]")
            for rec in result.recommendations:
                self.console.print(f"• {rec}")
    
    def _create_failed_result(self, 
                             auto_checks: List[CheckResult],
                             human_checks: List[CheckResult],
                             failed_items: List[str]) -> ReviewResult:
        """실패 결과 생성"""
        return ReviewResult(
            passed=False,
            auto_checks=auto_checks,
            human_checks=human_checks,
            failed_checks=failed_items,
            score=0.0,
            recommendations=["자동 검증 실패 항목들을 먼저 수정하세요."],
            timestamp=datetime.now()
        )
    
    def _calculate_score(self, all_checks: List[CheckResult]) -> float:
        """종합 점수 계산 (0.0 ~ 1.0)"""
        if not all_checks:
            return 0.0
        
        passed_count = sum(1 for check in all_checks if check.passed)
        return passed_count / len(all_checks)
    
    def _generate_recommendations(self, all_checks: List[CheckResult]) -> List[str]:
        """개선 권장사항 생성"""
        recommendations = []
        
        for check in all_checks:
            if not check.passed and check.fix_suggestion:
                recommendations.append(f"{check.item}: {check.fix_suggestion}")
        
        # 공통 권장사항
        if any(not check.passed for check in all_checks):
            recommendations.append("실패한 항목들을 수정 후 다시 검수받으세요.")
        
        return recommendations
    
    def _load_forbidden_expressions(self) -> List[str]:
        """금지 표현 목록 로드"""
        default_forbidden = [
            "무조건 수익", "100% 성공", "따라하면 수익",
            "투자 추천", "매수하세요", "매도하세요",
            "수익 보장", "확실한 수익", "위험 없는",
            "따라만 하면", "누구나 가능", "즉시 수익"
        ]
        
        # 설정에서 추가 금지 표현 로드
        config_forbidden = self.checklist_config.get('auto_checks', {}).get('prohibited_expressions', {}).get('forbidden_words', [])
        
        return default_forbidden + config_forbidden
    
    def _update_stats(self, result: ReviewResult):
        """통계 업데이트"""
        self.review_stats['total_reviews'] += 1
        
        if result.passed:
            self.review_stats['passed_reviews'] += 1
        else:
            self.review_stats['failed_reviews'] += 1
            
            # 실패 원인 통계
            for failed_item in result.failed_checks:
                if failed_item not in self.review_stats['common_failures']:
                    self.review_stats['common_failures'][failed_item] = 0
                self.review_stats['common_failures'][failed_item] += 1
        
        # 평균 점수 업데이트
        total_score = self.review_stats['avg_score'] * (self.review_stats['total_reviews'] - 1) + result.score
        self.review_stats['avg_score'] = total_score / self.review_stats['total_reviews']
    
    def get_review_stats(self) -> Dict[str, Any]:
        """검수 통계 반환"""
        stats = self.review_stats.copy()
        
        if stats['total_reviews'] > 0:
            stats['pass_rate'] = stats['passed_reviews'] / stats['total_reviews']
        else:
            stats['pass_rate'] = 0.0
        
        return stats
    
    def export_review_report(self, result: ReviewResult, output_path: str) -> bool:
        """검수 보고서 JSON 파일로 내보내기"""
        try:
            report = {
                'timestamp': result.timestamp.isoformat(),
                'passed': result.passed,
                'score': result.score,
                'auto_checks': [
                    {
                        'item': check.item,
                        'passed': check.passed,
                        'details': check.details,
                        'auto_fixable': check.auto_fixable,
                        'fix_suggestion': check.fix_suggestion
                    } for check in result.auto_checks
                ],
                'human_checks': [
                    {
                        'item': check.item,
                        'passed': check.passed,
                        'details': check.details,
                        'auto_fixable': check.auto_fixable,
                        'fix_suggestion': check.fix_suggestion
                    } for check in result.human_checks
                ],
                'failed_checks': result.failed_checks,
                'recommendations': result.recommendations,
                'review_stats': self.get_review_stats()
            }
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            return True
        except Exception as e:
            self.logger.error(f"검수 보고서 내보내기 실패: {e}")
            return False


if __name__ == "__main__":
    # 테스트 실행
    from pathlib import Path
    
    # 더미 설정
    config = {
        'quality_checklist': {
            'auto_checks': {
                'video_length': {'min_seconds': 30, 'max_seconds': 90},
                'video_resolution': {'required': '1080x1920'},
                'prohibited_expressions': {
                    'forbidden_words': ['무조건 수익', '투자 추천']
                }
            }
        }
    }
    
    # 더미 스크립트 데이터
    script_data = {
        'script': '오늘 자동매매봇이 흥미로운 결과를 보여줬어요. RSI 전략에 대해 설명드릴게요. 이것은 투자 조언이 아닌 개발 경험 공유입니다.',
        'titles': ['자동매매봇 RSI 전략 분석', 'Today 봇의 신기한 거래'],
        'format_type': 'format_b',
        'estimated_duration': 60
    }
    
    # 체크리스트 초기화 및 테스트
    checklist = HumanReviewChecklist(config)
    
    # 자동 검증만 테스트 (실제 영상 파일 없이)
    print("🧪 7항목 체크리스트 시스템 테스트")
    print("=" * 50)
    
    # 면책 고지 테스트
    disclaimer_check = checklist._check_legal_disclaimer(script_data)
    print(f"면책 고지 체크: {'✅ 통과' if disclaimer_check.passed else '❌ 실패'}")
    print(f"  상세: {disclaimer_check.details}")
    
    # 금지 표현 테스트
    forbidden_check = checklist._check_forbidden_expressions(script_data)
    print(f"금지 표현 체크: {'✅ 통과' if forbidden_check.passed else '❌ 실패'}")
    print(f"  상세: {forbidden_check.details}")
    
    print("\n✅ 체크리스트 시스템 정상 작동")