"""
YouTubeUploader 단위 테스트

Google API 의존성 없이 메타데이터 생성, 태그 생성, 통계 기능을 테스트합니다.

Author: 최팀장
Created: 2026-04-06
"""

import sys
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, PropertyMock

# 프로젝트 루트 경로 추가
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture
def mock_config():
    """테스트용 설정"""
    return {
        'upload': {
            'youtube': {
                'auto_upload': False,
                'privacy': 'public',
                'category_id': 27,
                'default_tags': ['자동매매', '알고리즘트레이딩', '파이썬', '개발', '크립토']
            }
        }
    }


@pytest.fixture
def mock_script_data():
    """테스트용 스크립트 데이터"""
    return {
        'titles': ['자동매매봇 RSI 분석 #1'],
        'script': '오늘은 RSI 지표를 활용한 매매 로직을 개발했습니다. 투자 조언이 아닌 개발 경험 공유입니다.',
        'format_type': 'format_b',
        'metadata': {
            'channel_name': '자동매매봇 개발일지',
            'trading_stats': {
                'total_profit_pct': 1.5,
                'win_rate': 0.67
            }
        }
    }


class TestYouTubeUploaderMetadata:
    """메타데이터 생성 테스트 — Google API 불필요"""
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_uploader_init_without_google_api(self, mock_config):
        """Google API 없이도 초기화 가능 (youtube=None)"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        assert uploader is not None
        assert uploader.youtube is None  # Google API 없으면 None
        assert hasattr(uploader, '_prepare_metadata')
        assert hasattr(uploader, 'upload_video')
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_prepare_metadata(self, mock_config, mock_script_data):
        """메타데이터 준비 테스트"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        metadata = uploader._prepare_metadata(mock_script_data)
        
        assert metadata['title'] == '자동매매봇 RSI 분석 #1'
        assert len(metadata['title']) <= 100  # YouTube 제한
        assert 'category_id' in metadata
        assert metadata['privacy_status'] == 'public'
        assert 'description' in metadata
        assert isinstance(metadata['tags'], list)
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_prepare_metadata_empty_titles(self, mock_config):
        """제목 없을 때 기본값 사용"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        script_data = {'titles': []}
        metadata = uploader._prepare_metadata(script_data)
        
        assert metadata['title'] == '자동매매봇 개발일지'
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_prepare_metadata_long_title_truncated(self, mock_config):
        """긴 제목 100자 제한"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        long_title = 'A' * 150
        script_data = {'titles': [long_title]}
        metadata = uploader._prepare_metadata(script_data)
        
        assert len(metadata['title']) <= 100


class TestYouTubeUploaderDescription:
    """설명 생성 테스트"""
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_description_has_disclaimer(self, mock_config, mock_script_data):
        """설명에 면책 고지 포함"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        description = uploader._generate_description(
            mock_script_data['script'], mock_script_data
        )
        
        assert '투자 조언' in description
        assert '개발 경험 공유' in description
        assert '개인 책임' in description or '책임' in description
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_description_has_script_summary(self, mock_config):
        """스크립트 요약 포함"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        script = '이것은 긴 스크립트입니다. ' * 20
        description = uploader._generate_description(script, {})
        
        assert '내용 요약' in description
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_description_has_hashtags(self, mock_config):
        """해시태그 포함"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        description = uploader._generate_description('', {})
        
        assert '#자동매매' in description
        assert '#크립토' in description


class TestYouTubeUploaderTags:
    """태그 생성 테스트"""
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_tags_format_b(self, mock_config, mock_script_data):
        """Format B (교육형) 태그"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        tags = uploader._generate_tags(mock_script_data)
        
        assert any(t in tags for t in ['교육', '기술설명', '알고리즘'])
        # 수익 > 0 → '수익' 태그
        assert '수익' in tags
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_tags_format_a(self, mock_config):
        """Format A (실적공개형) 태그"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        script_data = {
            'format_type': 'format_a',
            'metadata': {
                'trading_stats': {'total_profit_pct': 3.5}
            }
        }
        tags = uploader._generate_tags(script_data)
        
        assert any(t in tags for t in ['실적공개', '수익률'])
        assert '수익' in tags
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_tags_format_c_loss(self, mock_config):
        """Format C (실패분석형) — 손실일 때"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        script_data = {
            'format_type': 'format_c',
            'metadata': {
                'trading_stats': {'total_profit_pct': -2.5}
            }
        }
        tags = uploader._generate_tags(script_data)
        
        assert any(t in tags for t in ['실패분석', '디버깅'])
        assert '손실분석' in tags
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_generate_tags_max_15(self, mock_config):
        """태그 최대 15개 제한"""
        from upload_automation.youtube_uploader import YouTubeUploader
        
        large_config = {
            'upload': {
                'youtube': {
                    'default_tags': [f'태그{i}' for i in range(20)]
                }
            }
        }
        uploader = YouTubeUploader(large_config)
        
        script_data = {
            'format_type': 'format_a',
            'metadata': {'trading_stats': {'total_profit_pct': 1.0}}
        }
        tags = uploader._generate_tags(script_data)
        
        assert len(tags) <= 15


class TestYouTubeUploaderStats:
    """업로드 통계 테스트"""
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_upload_stats_tracking(self, mock_config):
        """업로드 성공/실패 통계 추적"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        uploader._update_upload_stats(True)
        uploader._update_upload_stats(True)
        uploader._update_upload_stats(False)
        
        stats = uploader.get_upload_stats()
        assert stats['total_uploads'] == 3
        assert stats['successful_uploads'] == 2
        assert stats['failed_uploads'] == 1
        assert stats['success_rate'] == pytest.approx(2/3, abs=0.01)
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_upload_stats_zero_division(self, mock_config):
        """업로드 0회일 때 success_rate 0.0"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        stats = uploader.get_upload_stats()
        assert stats['success_rate'] == 0.0
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_test_connection_returns_false_without_api(self, mock_config):
        """Google API 없으면 test_connection은 False 반환"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        result = uploader.test_connection()
        assert result is False


class TestYouTubeUploaderManualApproval:
    """수동 승인 모드 테스트"""
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_request_manual_approval(self, mock_config):
        """수동 승인 요청 결과"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        metadata = {
            'title': '테스트 영상',
            'description': '설명',
            'tags': [],
            'category_id': '27',
            'privacy_status': 'public'
        }
        
        result = uploader._request_manual_approval('/path/to/video.mp4', metadata)
        
        assert result['video_id'] == 'manual_pending'
        assert result['status'] == 'manual_approval_required'
        assert result['title'] == '테스트 영상'
    
    @patch('upload_automation.youtube_uploader.HAS_GOOGLE_API', False)
    def test_upload_video_manual_mode(self, mock_config, mock_script_data):
        """영상 업로드 (수동 모드) — 실제 Google API 호출 없이"""
        from upload_automation.youtube_uploader import YouTubeUploader
        uploader = YouTubeUploader(mock_config)
        
        result = uploader.upload_video('/path/to/video.mp4', mock_script_data)
        
        assert result is not None
        assert result['video_id'] == 'manual_pending'
        assert result['status'] == 'manual_approval_required'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
