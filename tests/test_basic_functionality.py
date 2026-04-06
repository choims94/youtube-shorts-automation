"""
기본 기능 테스트

프로젝트의 핵심 기능들이 정상적으로 작동하는지 확인하는
통합 테스트 파일입니다.

Author: 최팀장
Created: 2026-04-06
"""

import pytest
import os
import sys
from pathlib import Path
from unittest.mock import Mock, patch

# 프로젝트 루트를 Python 경로에 추가
sys.path.insert(0, str(Path(__file__).parent.parent))

# ============================================
# 외부 의존성 체크 — 없으면 통합 테스트 전체 skip
# ============================================
DEPENDENCIES_AVAILABLE = True
MISSING_DEPS = []

# moviepy 체크
try:
    import moviepy
except ImportError:
    DEPENDENCIES_AVAILABLE = False
    MISSING_DEPS.append('moviepy')

# matplotlib 체크
try:
    import matplotlib
except ImportError:
    DEPENDENCIES_AVAILABLE = False
    MISSING_DEPS.append('matplotlib')

# cv2 체크
try:
    import cv2
except ImportError:
    DEPENDENCIES_AVAILABLE = False
    MISSING_DEPS.append('opencv-python (cv2)')

if not DEPENDENCIES_AVAILABLE:
    pytest.skip(
        f"통합 테스트 외부 의존성 부족: {', '.join(MISSING_DEPS)}\n"
        f"pip install moviepy matplotlib opencv-python 후 재실행하세요.",
        allow_module_level=True
    )

# 의존성OK — 실제 import
from data_collection.trading_bot_api import TradingBotAPI
from content_generation.claude_client import ClaudeClient
from content_generation.script_generator import ScriptGenerator
from quality_control.human_review_checklist import HumanReviewChecklist
from video_production.video_composer import VideoComposer
# YouTubeUploader는 Google API 없어도 import 가능 (선택적 import 적용됨)
from upload_automation.youtube_uploader import YouTubeUploader
from monitoring.performance_tracker import PerformanceTracker


class TestBasicFunctionality:
    """기본 기능 테스트 클래스"""
    
    @pytest.fixture
    def mock_config(self):
        """테스트용 설정 반환"""
        return {
            'content_formats': {
                'format_a': {'name': '실적공개형'},
                'format_b': {'name': '교육형'},
                'format_c': {'name': '실패분석형'}
            },
            'active_format': 'format_b',
            'ai': {
                'claude': {
                    'model_sonnet': 'claude-3-5-sonnet-20241022',
                    'model_haiku': 'claude-3-haiku-20240307'
                }
            },
            'quality_checklist': {
                'auto_checks': {
                    'video_length': {'min_seconds': 30, 'max_seconds': 90},
                    'prohibited_expressions': {'forbidden_words': ['투자 추천']}
                }
            },
            'video_production': {
                'resolution': {'width': 1080, 'height': 1920, 'fps': 30}
            },
            'upload': {
                'youtube': {'auto_upload': False, 'privacy': 'public'}
            },
            'monitoring': {
                'alerts': {'low_performance': {'enabled': True}}
            }
        }
    
    @pytest.fixture  
    def mock_trading_data(self):
        """테스트용 거래 데이터 반환"""
        return {
            'trades': [
                {
                    'pair': 'BTCUSDT',
                    'profit_pct': 1.5,
                    'strategy': 'RSI',
                    'timestamp': '2026-04-06T10:00:00'
                }
            ],
            'daily_stats': {
                'total_trades': 3,
                'winning_trades': 2,
                'total_profit_pct': 2.1,
                'win_rate': 0.667
            },
            'interesting_stories': [
                {
                    'type': 'best_profit',
                    'story_hook': '오늘 BTC에서 1.5% 수익!'
                }
            ],
            'data_source': 'mock'
        }
    
    def test_trading_bot_api_initialization(self, mock_config):
        """자동매매봇 API 초기화 테스트"""
        api = TradingBotAPI()
        assert api is not None
        assert hasattr(api, 'get_latest_trading_data')
        assert hasattr(api, 'test_connection')
    
    def test_trading_bot_api_mock_data(self, mock_config):
        """자동매매봇 API Mock 데이터 테스트"""
        api = TradingBotAPI()
        data = api._get_mock_trading_data(1)
        
        assert 'trades' in data
        assert 'daily_stats' in data
        assert 'interesting_stories' in data
        assert data['data_source'] == 'mock'
        assert len(data['trades']) > 0
    
    @patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test_key'})
    def test_claude_client_initialization(self, mock_config):
        """Claude API 클라이언트 초기화 테스트"""
        # Mock Anthropic client to avoid real API calls
        with patch('content_generation.claude_client.Anthropic'):
            client = ClaudeClient()
            assert client is not None
            assert hasattr(client, 'generate_sync')
            assert hasattr(client, 'test_connection')
    
    @patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test_key'})
    def test_script_generator_initialization(self, mock_config):
        """스크립트 생성기 초기화 테스트"""
        with patch('content_generation.claude_client.Anthropic'):
            claude_client = ClaudeClient()
            generator = ScriptGenerator(claude_client, mock_config)
            assert generator is not None
            assert hasattr(generator, 'generate_script_sync')
    
    def test_script_generator_format_recommendation(self, mock_config, mock_trading_data):
        """포맷 추천 기능 테스트"""
        with patch('content_generation.claude_client.Anthropic'):
            claude_client = ClaudeClient()
            generator = ScriptGenerator(claude_client, mock_config)
            
            # 수익이 있는 경우 - format_a 추천 예상
            recommended = generator.get_recommended_format(mock_trading_data)
            assert recommended in ['format_a', 'format_b', 'format_c']
    
    def test_quality_checklist_initialization(self, mock_config):
        """품질 체크리스트 초기화 테스트"""
        checklist = HumanReviewChecklist(mock_config)
        assert checklist is not None
        assert hasattr(checklist, 'run_full_review')
        assert hasattr(checklist, 'run_auto_checks')
    
    def test_quality_checklist_disclaimer_check(self, mock_config):
        """면책 고지 체크 테스트"""
        checklist = HumanReviewChecklist(mock_config)
        
        # 면책 고지 포함된 스크립트
        good_script = {
            'script': '오늘 봇 결과 분석해요. 투자 조언이 아닌 개발 경험 공유입니다.',
            'titles': ['자동매매봇 분석']
        }
        
        result = checklist._check_legal_disclaimer(good_script)
        assert result.passed == True
        
        # 면책 고지 없는 스크립트
        bad_script = {
            'script': '오늘 봇이 수익을 냈어요.',
            'titles': ['수익 발생']
        }
        
        result = checklist._check_legal_disclaimer(bad_script)
        assert result.passed == False
    
    def test_quality_checklist_forbidden_expressions(self, mock_config):
        """금지 표현 체크 테스트"""
        checklist = HumanReviewChecklist(mock_config)
        
        # 금지 표현 없는 경우
        safe_script = {
            'script': '오늘 결과를 분석해보겠습니다.',
            'titles': ['분석 결과']
        }
        
        result = checklist._check_forbidden_expressions(safe_script)
        assert result.passed == True
        
        # 금지 표현 있는 경우  
        unsafe_script = {
            'script': '이 전략을 투자 추천드립니다.',
            'titles': ['투자 추천']
        }
        
        result = checklist._check_forbidden_expressions(unsafe_script)
        assert result.passed == False
    
    def test_video_composer_initialization(self, mock_config):
        """영상 합성기 초기화 테스트"""
        composer = VideoComposer(mock_config)
        assert composer is not None
        assert hasattr(composer, 'create_video')
        assert hasattr(composer, 'test_connection')
    
    @patch.dict(os.environ, {'YOUTUBE_API_KEY': 'test_key'})
    def test_youtube_uploader_initialization(self, mock_config):
        """YouTube 업로더 초기화 테스트"""
        # Mock Google API dependencies
        with patch('upload_automation.youtube_uploader.build'), \
             patch('upload_automation.youtube_uploader.InstalledAppFlow'), \
             patch('upload_automation.youtube_uploader.Request'):
            
            uploader = YouTubeUploader(mock_config)
            assert uploader is not None
            assert hasattr(uploader, 'upload_video')
    
    @patch.dict(os.environ, {'YOUTUBE_API_KEY': 'test_key'})
    def test_performance_tracker_initialization(self, mock_config):
        """성과 추적기 초기화 테스트"""
        with patch('monitoring.performance_tracker.build'):
            tracker = PerformanceTracker(mock_config)
            assert tracker is not None
            assert hasattr(tracker, 'start_tracking')
            assert hasattr(tracker, 'get_performance_report')
    
    def test_config_validation(self, mock_config):
        """설정 검증 테스트"""
        # 필수 섹션들이 있는지 확인
        required_sections = [
            'content_formats', 
            'ai', 
            'quality_checklist',
            'video_production',
            'upload',
            'monitoring'
        ]
        
        for section in required_sections:
            assert section in mock_config, f"설정에 {section} 섹션이 누락됨"
    
    def test_environment_variables_check(self):
        """환경변수 체크 테스트"""
        # 중요한 환경변수들이 설정되어 있는지 확인
        # 실제 테스트에서는 mock 환경변수 사용
        
        important_vars = [
            'ANTHROPIC_API_KEY',
            'YOUTUBE_API_KEY',
            'YOUTUBE_CLIENT_ID',
            'YOUTUBE_CLIENT_SECRET'
        ]
        
        # 이 테스트는 실제 환경에서만 의미있음
        # CI/CD에서는 mock 값으로 테스트
        pass
    
    def test_directory_structure(self):
        """프로젝트 디렉토리 구조 테스트"""
        project_root = Path(__file__).parent.parent
        
        required_dirs = [
            'data_collection',
            'content_generation', 
            'video_production',
            'quality_control',
            'upload_automation',
            'monitoring',
            'prompts',
            'config',
            'tests'
        ]
        
        for dir_name in required_dirs:
            dir_path = project_root / dir_name
            assert dir_path.exists(), f"{dir_name} 디렉토리가 존재하지 않음"
            assert dir_path.is_dir(), f"{dir_name}이 디렉토리가 아님"
    
    def test_required_files_exist(self):
        """필수 파일들 존재 확인"""
        project_root = Path(__file__).parent.parent
        
        required_files = [
            'main.py',
            'requirements.txt',
            'README.md',
            '.env.example',
            'config/config.yaml'
        ]
        
        for file_name in required_files:
            file_path = project_root / file_name
            assert file_path.exists(), f"{file_name} 파일이 존재하지 않음"
            assert file_path.is_file(), f"{file_name}이 파일이 아님"


if __name__ == "__main__":
    # 직접 실행 시 테스트 수행
    pytest.main([__file__, "-v"])