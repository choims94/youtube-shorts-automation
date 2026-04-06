"""
VideoInfoCache 및 병렬 검증 테스트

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


class TestVideoInfoCache(unittest.TestCase):
    """VideoInfoCache 클래스 테스트"""
    
    def test_metadata_defaults(self):
        """메타데이터 기본값 테스트"""
        from utils.video_info_cache import VideoInfoCache, VideoMetadata
        
        meta = VideoMetadata(path="/test/video.mp4")
        self.assertEqual(meta.path, "/test/video.mp4")
        self.assertEqual(meta.duration, 0.0)
        self.assertEqual(meta.width, 0)
        self.assertEqual(meta.height, 0)
        self.assertEqual(meta.fps, 0.0)
        self.assertFalse(meta.is_loaded)
        self.assertIsNone(meta.load_error)
    
    def test_aspect_ratio_calculation(self):
        """종횡비 계산 테스트"""
        from utils.video_info_cache import VideoMetadata
        
        # 1080x1920 (9:16)
        meta = VideoMetadata(path="/test.mp4", width=1080, height=1920, is_loaded=True)
        self.assertAlmostEqual(meta.aspect_ratio, 9 / 16, places=4)
        self.assertTrue(meta.is_vertical_9_16)
        
        # 1920x1080 (16:9) — 세로 아님
        meta = VideoMetadata(path="/test.mp4", width=1920, height=1080, is_loaded=True)
        self.assertAlmostEqual(meta.aspect_ratio, 16 / 9, places=4)
        self.assertFalse(meta.is_vertical_9_16)
    
    def test_resolution_property(self):
        """해상도 property 테스트"""
        from utils.video_info_cache import VideoMetadata
        
        meta = VideoMetadata(path="/test.mp4", width=1080, height=1920, is_loaded=True)
        self.assertEqual(meta.resolution, (1080, 1920))
    
    def test_video_info_cache_repr(self):
        """VideoInfoCache repr 테스트"""
        from utils.video_info_cache import VideoInfoCache
        
        cache = VideoInfoCache("/test/video.mp4")
        
        # 로드 전
        self.assertIn("not loaded", repr(cache))
        
        # 로드 후
        cache.metadata.is_loaded = True
        cache.metadata.width = 1080
        cache.metadata.height = 1920
        cache.metadata.duration = 45.0
        cache.metadata.fps = 30.0
        
        repr_str = repr(cache)
        self.assertIn("1080x1920", repr_str)
        self.assertIn("45.0s", repr_str)
        self.assertIn("30.0fps", repr_str)
    
    def test_global_cache_singleton(self):
        """글로벌 캐시 싱글턴 테스트"""
        from utils.video_info_cache import get_cached_video, VideoInfoCache, _global_cache
        
        # 직접 테스트
        from utils import video_info_cache
        video_info_cache._global_cache.clear()  # 초기화
        
        cache1 = get_cached_video("/test/video.mp4")
        cache2 = get_cached_video("/test/video.mp4")
        
        # 같은 객체여야 함
        self.assertIs(cache1, cache2)
        
        # 다른 경로 = 다른 객체
        video_info_cache._global_cache.clear()
        cache3 = get_cached_video("/test/a.mp4")
        cache4 = get_cached_video("/test/b.mp4")
        
        self.assertIsNot(cache3, cache4)
    
    def test_clear_cache(self):
        """캐시 초기화 테스트"""
        from utils import video_info_cache
        
        video_info_cache._global_cache.clear()
        video_info_cache._global_cache["test"] = MagicMock()
        self.assertIn("test", video_info_cache._global_cache)
        
        from utils.video_info_cache import clear_video_cache
        clear_video_cache()
        
        self.assertEqual(len(video_info_cache._global_cache), 0)
    
    def test_load_success(self):
        """로드 성공 테스트 — sys.modules mock 방식"""
        # moviepy를 sys.modules에 mock 주입
        mock_moviepy = MagicMock()
        mock_moviepy_editor = MagicMock()
        mock_clip_class = MagicMock()
        
        mock_clip = MagicMock()
        mock_clip.duration = 45.0
        mock_clip.size = (1080, 1920)
        mock_clip.fps = 30.0
        mock_clip_class.return_value = mock_clip
        
        mock_moviepy_editor.VideoFileClip = mock_clip_class
        mock_moviepy.editor = mock_moviepy_editor
        
        with patch.dict(sys.modules, {
            'moviepy': mock_moviepy,
            'moviepy.editor': mock_moviepy_editor,
        }):
            # reload to pick up mock
            from utils import video_info_cache
            if 'utils.video_info_cache' in sys.modules:
                del sys.modules['utils.video_info_cache']
            
            from utils.video_info_cache import VideoInfoCache
            
            with patch('pathlib.Path.exists', return_value=True), \
                 patch('pathlib.Path.stat') as mock_stat:
                mock_stat.return_value.st_size = 1024 * 1024
                cache = VideoInfoCache("/test/video.mp4")
                result = cache.load()
            
            self.assertTrue(result)
            self.assertTrue(cache.metadata.is_loaded)
            self.assertEqual(cache.duration, 45.0)
            self.assertEqual(cache.resolution, (1080, 1920))
            self.assertEqual(cache.fps, 30.0)
            self.assertEqual(cache.metadata.file_size_bytes, 1024 * 1024)
            mock_clip_class.assert_called_once()
    
    def test_load_failure(self):
        """로드 실패 테스트 — sys.modules mock 방식"""
        mock_moviepy = MagicMock()
        mock_moviepy_editor = MagicMock()
        mock_clip_class = MagicMock()
        mock_clip_class.side_effect = RuntimeError("Invalid video file")
        
        mock_moviepy_editor.VideoFileClip = mock_clip_class
        mock_moviepy.editor = mock_moviepy_editor
        
        with patch.dict(sys.modules, {
            'moviepy': mock_moviepy,
            'moviepy.editor': mock_moviepy_editor,
        }):
            if 'utils.video_info_cache' in sys.modules:
                del sys.modules['utils.video_info_cache']
            
            from utils.video_info_cache import VideoInfoCache
            
            cache = VideoInfoCache("/test/broken.mp4")
            result = cache.load()
            
            self.assertFalse(result)
            self.assertTrue(cache.metadata.is_loaded)
            self.assertIsNotNone(cache.metadata.load_error)
            self.assertIn("Invalid video file", cache.metadata.load_error)


class TestParallelValidation(unittest.TestCase):
    """병렬 검증 테스트"""
    
    def test_concurrent_checks_same_cache(self):
        """같은 캐시로 동시 검증 테스트"""
        mock_moviepy = MagicMock()
        mock_moviepy_editor = MagicMock()
        mock_clip_class = MagicMock()
        
        mock_clip = MagicMock()
        mock_clip.duration = 45.0
        mock_clip.size = (1080, 1920)
        mock_clip.fps = 30.0
        mock_clip_class.return_value = mock_clip
        
        mock_moviepy_editor.VideoFileClip = mock_clip_class
        mock_moviepy.editor = mock_moviepy_editor
        
        with patch.dict(sys.modules, {
            'moviepy': mock_moviepy,
            'moviepy.editor': mock_moviepy_editor,
        }):
            if 'utils.video_info_cache' in sys.modules:
                del sys.modules['utils.video_info_cache']
            
            from utils.video_info_cache import VideoInfoCache, get_cached_video
            from utils import video_info_cache
            
            video_info_cache._global_cache.clear()
            
            # 같은 경로에 대해 여러 번 캐시 요청
            cache1 = get_cached_video("/test/video.mp4")
            cache2 = get_cached_video("/test/video.mp4")
            
            # 두 캐시는 동일한 객체
            self.assertIs(cache1, cache2)
            
            # 한 번만 로드됨
            with patch('pathlib.Path.exists', return_value=True), \
                 patch('pathlib.Path.stat') as mock_stat:
                mock_stat.return_value.st_size = 1000
                cache1.load()
            
            # 캐시된 값 사용
            self.assertEqual(cache2.duration, 45.0)
            self.assertEqual(cache2.resolution, (1080, 1920))
            
            # VideoFileClip은 한 번만 호출됨
            self.assertEqual(mock_clip_class.call_count, 1)


if __name__ == '__main__':
    unittest.main()
