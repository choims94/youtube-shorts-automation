#!/usr/bin/env python3
"""
유튜브 쇼츠 자동화 - 메인 실행 파일

Usage:
    python main.py --mode test               # 테스트 모드
    python main.py --mode generate           # 대본 생성만
    python main.py --mode video              # 영상 제작까지
    python main.py --mode full               # 업로드까지 전체
    python main.py --format A                # 특정 포맷 지정
    python main.py --dry-run                 # 실제 업로드 안함

Author: 최팀장
Created: 2026-04-06
Version: 1.0.0
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional
import click
import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

# 프로젝트 루트 디렉토리를 Python 경로에 추가
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# 로컬 모듈 import
from data_collection.trading_bot_api import TradingBotAPI
from content_generation.claude_client import ClaudeClient
from content_generation.script_generator import ScriptGenerator
from video_production.video_composer import VideoComposer
from quality_control.human_review_checklist import HumanReviewChecklist
from upload_automation.youtube_uploader import YouTubeUploader
from monitoring.performance_tracker import PerformanceTracker

# Rich 콘솔 설정
console = Console()

def setup_logging(log_level: str = "INFO") -> None:
    """로깅 설정"""
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "main.log"),
            logging.StreamHandler(sys.stdout)
        ]
    )

def load_config() -> dict:
    """설정 파일 로드"""
    config_path = PROJECT_ROOT / "config" / "config.yaml"
    
    if not config_path.exists():
        console.print(f"[red]설정 파일을 찾을 수 없습니다: {config_path}[/red]")
        sys.exit(1)
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    console.print(f"[green]설정 파일 로드 완료: {config_path}[/green]")
    return config

def check_dependencies() -> bool:
    """필수 의존성 체크"""
    required_env_vars = [
        "ANTHROPIC_API_KEY",
        "YOUTUBE_API_KEY"
    ]
    
    missing_vars = []
    for var in required_env_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        console.print(f"[red]필수 환경변수가 누락되었습니다: {', '.join(missing_vars)}[/red]")
        console.print("[yellow].env 파일을 확인해주세요.[/yellow]")
        return False
    
    return True

def display_banner():
    """프로젝트 배너 출력"""
    banner_text = Text.from_markup(
        "[bold blue]유튜브 쇼츠 자동화 시스템[/bold blue]\n"
        "[dim]자동매매봇 기반 콘텐츠 자동 생성[/dim]\n\n"
        "[green]Phase: MVP | 비용: $1/월 | 포맷: A/B/C[/green]"
    )
    
    panel = Panel(
        banner_text,
        title="[bold]🎬 YouTube Shorts Automation[/bold]",
        border_style="blue",
        padding=(1, 2)
    )
    
    console.print(panel)

class ShortsAutomationPipeline:
    """메인 파이프라인 클래스"""
    
    def __init__(self, config: dict):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 각 모듈 초기화
        self.trading_api = TradingBotAPI()
        self.claude_client = ClaudeClient(config)
        self.script_generator = ScriptGenerator(self.claude_client, config)
        self.video_composer = VideoComposer(config)
        self.quality_checker = HumanReviewChecklist(config)
        self.youtube_uploader = YouTubeUploader(config)
        self.performance_tracker = PerformanceTracker(config)
    
    def run_test_mode(self) -> bool:
        """테스트 모드 실행"""
        console.print("[yellow]🧪 테스트 모드 실행 중...[/yellow]")
        
        try:
            # 1. 설정 검증
            console.print("1. 설정 검증...")
            if not self._validate_config():
                return False
            
            # 2. API 연결 테스트
            console.print("2. API 연결 테스트...")
            if not self._test_api_connections():
                return False
            
            # 3. 더미 데이터로 대본 생성 테스트
            console.print("3. 대본 생성 테스트...")
            if not self._test_script_generation():
                return False
            
            console.print("[green]✅ 모든 테스트 통과![/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]❌ 테스트 실패: {e}[/red]")
            return False
    
    def run_generation_mode(self, content_format: str = None) -> Optional[dict]:
        """대본 생성 모드"""
        console.print("[cyan]📝 대본 생성 모드 실행 중...[/cyan]")
        
        try:
            # 1. 거래 데이터 수집
            console.print("1. 자동매매봇 데이터 수집...")
            trading_data = self.trading_api.get_latest_trading_data()
            
            # 2. 콘텐츠 포맷 결정
            format_key = content_format or self.config['active_format']
            console.print(f"2. 콘텐츠 포맷: {format_key}")
            
            # 3. 대본 생성
            console.print("3. Claude AI로 대본 생성...")
            script_data = self.script_generator.generate_script(
                trading_data=trading_data,
                content_format=format_key
            )
            
            console.print("[green]✅ 대본 생성 완료![/green]")
            return script_data
            
        except Exception as e:
            console.print(f"[red]❌ 대본 생성 실패: {e}[/red]")
            return None
    
    def run_video_mode(self, script_data: dict) -> Optional[str]:
        """영상 제작 모드"""
        console.print("[magenta]🎬 영상 제작 모드 실행 중...[/magenta]")
        
        try:
            # 1. 영상 합성
            console.print("1. MoviePy로 영상 합성...")
            video_path = self.video_composer.create_video(script_data)
            
            # 2. 자동 품질 검증
            console.print("2. 자동 품질 검증...")
            auto_check_result = self.quality_checker.run_auto_checks(video_path, script_data)
            
            if not auto_check_result.passed:
                console.print(f"[red]❌ 자동 검증 실패: {auto_check_result.failed_checks}[/red]")
                return None
            
            # 3. 인간 검수 (대화형)
            console.print("3. 인간 검수...")
            human_check_result = self.quality_checker.run_human_checks(video_path, script_data)
            
            if not human_check_result.passed:
                console.print(f"[red]❌ 인간 검수 실패[/red]")
                return None
            
            console.print("[green]✅ 영상 제작 완료![/green]")
            return video_path
            
        except Exception as e:
            console.print(f"[red]❌ 영상 제작 실패: {e}[/red]")
            return None
    
    def run_full_mode(self, content_format: str = None, dry_run: bool = False) -> bool:
        """전체 파이프라인 실행"""
        console.print("[bold green]🚀 전체 파이프라인 실행 중...[/bold green]")
        
        try:
            # 1. 대본 생성
            script_data = self.run_generation_mode(content_format)
            if not script_data:
                return False
            
            # 2. 영상 제작
            video_path = self.run_video_mode(script_data)
            if not video_path:
                return False
            
            # 3. YouTube 업로드
            if not dry_run:
                console.print("3. YouTube 업로드...")
                upload_result = self.youtube_uploader.upload_video(
                    video_path=video_path,
                    script_data=script_data
                )
                
                if upload_result:
                    console.print(f"[green]✅ 업로드 성공! Video ID: {upload_result['video_id']}[/green]")
                    
                    # 4. 성과 추적 시작
                    self.performance_tracker.start_tracking(upload_result['video_id'])
                else:
                    console.print("[red]❌ 업로드 실패[/red]")
                    return False
            else:
                console.print("[yellow]🏁 Dry Run 모드 - 업로드 건너뛰기[/yellow]")
            
            console.print("[bold green]🎉 전체 파이프라인 성공 완료![/bold green]")
            return True
            
        except Exception as e:
            console.print(f"[red]❌ 파이프라인 실패: {e}[/red]")
            return False
    
    def run_ai_visual_mode(self, topic: Optional[str] = None, content_format: Optional[str] = None, dry_run: bool = False) -> bool:
        """AI 비주얼 모드 — 주제만 입력하면 영상 완성"""
        console.print("[bold cyan]🎨 AI 비주얼 파이프라인 실행 중...[/bold cyan]")
        
        try:
            # 1. 주제 입력 (없으면 프롬프트)
            if not topic:
                topic = console.input("[yellow]📝 영상 주제를 입력하세요: [/yellow]")
            if not topic:
                console.print("[red]주제가 필요합니다.[/red]")
                return False
            
            console.print(f"1. 주제: [bold]{topic}[/bold]")
            
            # 2. 대본 생성
            console.print("2. Claude AI로 대본 생성...")
            script_data = self.script_generator.generate_script(
                trading_data={"topic": topic},
                content_format=content_format or self.config.get('active_format', 'format_b')
            )
            if not script_data or 'script' not in script_data:
                console.print("[red]❌ 대본 생성 실패[/red]")
                return False
            
            script_text = script_data.get('script', '')
            console.print(f"[dim]대본: {script_text[:100]}...[/dim]")
            
            # 3. AI 비주얼 영상 생성
            console.print("3. AI 비주얼 영상 합성 (이미지+효과 자동)...")
            output_path = self.video_composer.create_video_with_images(
                script=script_text,
                script_data=script_data,
            )
            
            console.print(f"[green]✅ 영상 생성 완료: {output_path}[/green]")
            
            # 4. 품질 검증 (선택적)
            console.print("4. 자동 품질 검증...")
            auto_check = self.quality_checker.run_auto_checks(output_path, script_data)
            if auto_check.passed:
                console.print("[green]✅ 품질 검증 통과[/green]")
            else:
                console.print(f"[yellow]⚠️ 품질 경고: {auto_check.failed_checks}[/yellow]")
            
            if not dry_run:
                console.print("5. YouTube 업로드...")
                upload_result = self.youtube_uploader.upload_video(
                    video_path=output_path,
                    script_data=script_data
                )
                if upload_result:
                    console.print(f"[green]✅ 업로드 성공! Video ID: {upload_result.get('video_id', 'N/A')}[/green]")
                    self.performance_tracker.start_tracking(upload_result.get('video_id', ''))
                else:
                    console.print("[yellow]⚠️ 업로드 실패 (로컬 파일은 보존됨)[/yellow]")
            
            return True
            
        except Exception as e:
            console.print(f"[red]❌ AI 비주얼 모드 실패: {e}[/red]")
            if self.config.get('mode', {}).get('debug', False):
                console.print_exception()
            return False
    
    def _validate_config(self) -> bool:
        """설정 유효성 검증"""
        required_sections = ['ai', 'video_production', 'quality_checklist']
        
        for section in required_sections:
            if section not in self.config:
                console.print(f"[red]설정에 {section} 섹션이 없습니다.[/red]")
                return False
        
        return True
    
    def _test_api_connections(self) -> bool:
        """API 연결 테스트"""
        try:
            # Claude API 테스트
            if not self.claude_client.test_connection():
                console.print("[red]Claude API 연결 실패[/red]")
                return False
            
            # YouTube API 테스트
            if not self.youtube_uploader.test_connection():
                console.print("[red]YouTube API 연결 실패[/red]")
                return False
            
            console.print("[green]모든 API 연결 성공[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]API 연결 테스트 실패: {e}[/red]")
            return False
    
    def _test_script_generation(self) -> bool:
        """대본 생성 테스트"""
        try:
            # 더미 데이터로 테스트
            dummy_trading_data = {
                "trades": [{"pair": "BTCUSDT", "profit_pct": 2.5, "strategy": "RSI"}],
                "total_profit": 25.0,
                "win_rate": 0.75
            }
            
            script_data = self.script_generator.generate_script(
                trading_data=dummy_trading_data,
                content_format="format_b"  # 가장 안전한 교육형
            )
            
            if script_data and 'script' in script_data:
                console.print("[green]대본 생성 테스트 성공[/green]")
                return True
            else:
                console.print("[red]대본 생성 테스트 실패 - 빈 결과[/red]")
                return False
                
        except Exception as e:
            console.print(f"[red]대본 생성 테스트 실패: {e}[/red]")
            return False

@click.command()
@click.option('--mode',
              type=click.Choice(['test', 'generate', 'video', 'full', 'ai-visual']),
              default='test',
              help='실행 모드 선택')
@click.option('--format', 'content_format',
              type=click.Choice(['format_a', 'format_b', 'format_c']),
              help='콘텐츠 포맷 지정 (A: 실적공개, B: 교육, C: 실패분석)')
@click.option('--topic',
              type=str,
              help='AI 비주얼 모드에서 사용할 주제')
@click.option('--dry-run',
              is_flag=True,
              help='실제 업로드하지 않음 (테스트용)')
@click.option('--debug',
              is_flag=True,
              help='디버그 모드 활성화')
def main(mode: str, content_format: Optional[str], topic: Optional[str], dry_run: bool, debug: bool):
    """유튜브 쇼츠 자동화 메인 프로그램"""
    
    try:
        # 환경 설정
        load_dotenv()
        setup_logging("DEBUG" if debug else "INFO")
        
        # 배너 출력
        display_banner()
        
        # 의존성 체크
        if not check_dependencies():
            sys.exit(1)
        
        # 설정 로드
        config = load_config()
        
        # 파이프라인 초기화
        pipeline = ShortsAutomationPipeline(config)
        
        # 모드에 따라 실행
        if mode == 'test':
            success = pipeline.run_test_mode()
        elif mode == 'generate':
            result = pipeline.run_generation_mode(content_format)
            success = result is not None
            if success:
                console.print(f"[blue]생성된 대본:\n{result['script'][:200]}...[/blue]")
        elif mode == 'video':
            # 먼저 대본 생성
            script_data = pipeline.run_generation_mode(content_format)
            if script_data:
                video_path = pipeline.run_video_mode(script_data)
                success = video_path is not None
                if success:
                    console.print(f"[blue]영상 파일: {video_path}[/blue]")
            else:
                success = False
        elif mode == 'full':
            success = pipeline.run_full_mode(content_format, dry_run)
        elif mode == 'ai-visual':
            # 주제 기반 AI 비주얼 영상 생성 (이미지+효과 자동)
            success = pipeline.run_ai_visual_mode(topic, content_format, dry_run)
        
        # 결과 처리
        if success:
            console.print(f"[bold green]🎉 {mode} 모드 성공 완료![/bold green]")
            sys.exit(0)
        else:
            console.print(f"[bold red]❌ {mode} 모드 실패[/bold red]")
            sys.exit(1)
            
    except KeyboardInterrupt:
        console.print("\n[yellow]사용자에 의해 중단됨[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[bold red]예상치 못한 오류: {e}[/bold red]")
        if debug:
            import traceback
            console.print(traceback.format_exc())
        sys.exit(1)

if __name__ == "__main__":
    main()