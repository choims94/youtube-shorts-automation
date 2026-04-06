"""
영상 정보 캐시 클래스

동일 영상 파일을 여러 번 열어 발생하는 성능/메모리 문제를 해결합니다.
한 번 로드하여 모든 검증에서 재사용합니다.

Author: 최팀장
Created: 2026-04-06
"""

import logging
import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# moviepy 선택적 import (테스트 환경에서 없을 수 있음)
try:
    from moviepy.editor import VideoFileClip
    HAS_MOVIEPY = True
except ImportError:
    VideoFileClip = None  # type: ignore
    HAS_MOVIEPY = False


@dataclass
class VideoMetadata:
    """영상 메타데이터"""
    path: str
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    file_size_bytes: int = 0
    is_loaded: bool = False
    load_error: Optional[str] = None
    
    @property
    def resolution(self) -> Tuple[int, int]:
        return (self.width, self.height)
    
    @property
    def aspect_ratio(self) -> float:
        if self.height == 0:
            return 0.0
        return self.width / self.height
    
    @property
    def is_vertical_9_16(self) -> bool:
        """9:16 세로 비율인지 확인 (±1% 오차 허용)"""
        return abs(self.aspect_ratio - (9 / 16)) < 0.01


class VideoInfoCache:
    """
    영상 정보 캐시
    
    VideoFileClip은 한 번만 로드하고,
    모든 속성에 캐시된 메타데이터를 사용합니다.
    """
    
    def __init__(self, video_path: str):
        self.video_path = video_path
        self.metadata = VideoMetadata(path=video_path)
        self._clip = None  # VideoFileClip 인스턴스 (lazy loading)
    
    def load(self) -> bool:
        """
        영상 메타데이터 로드 - VideoFileClip을 한 번만 열고 모든 정보를 추출.
        호출이 끝난 후 자동으로 클립을 닫습니다 (메모리 정리).
        
        Returns:
            로드 성공 여부
        """
        if self.metadata.is_loaded:
            return self.metadata.load_error is None
        
        try:
            if not HAS_MOVIEPY or VideoFileClip is None:
                raise ImportError("moviepy가 설치되어 있지 않습니다")
            
            clip = VideoFileClip(self.video_path)
            
            self.metadata.duration = clip.duration
            self.metadata.width = clip.size[0]
            self.metadata.height = clip.size[1]
            self.metadata.fps = clip.fps
            
            clip.close()  # 즉시 닫기 (메모리 해제)
            
            # 파일 크기
            file_path = Path(self.video_path)
            if file_path.exists():
                self.metadata.file_size_bytes = file_path.stat().st_size
            
            self.metadata.is_loaded = True
            logger.info(f"영상 메타데이터 로드 완료: {self.metadata.width}x{self.metadata.height}, "
                       f"{self.metadata.duration:.1f}초, {self.metadata.fps}fps")
            return True
            
        except Exception as e:
            self.metadata.is_loaded = True
            self.metadata.load_error = str(e)
            logger.error(f"영상 메타데이터 로드 실패: {e}")
            return False
    
    @property
    def duration(self) -> float:
        if not self.metadata.is_loaded:
            self.load()
        return self.metadata.duration
    
    @property
    def resolution(self) -> Tuple[int, int]:
        if not self.metadata.is_loaded:
            self.load()
        return (self.metadata.width, self.metadata.height)
    
    @property
    def fps(self) -> float:
        if not self.metadata.is_loaded:
            self.load()
        return self.metadata.fps
    
    def get_all_properties(self) -> Dict:
        """모든 메타데이터를 딕셔너리로 반환"""
        if not self.metadata.is_loaded:
            self.load()
        return {
            'path': self.metadata.path,
            'duration': self.metadata.duration,
            'width': self.metadata.width,
            'height': self.metadata.height,
            'fps': self.metadata.fps,
            'file_size_bytes': self.metadata.file_size_bytes,
            'is_loaded': self.metadata.is_loaded,
            'load_error': self.metadata.load_error,
        }
    
    def __repr__(self) -> str:
        if self.metadata.is_loaded:
            if self.metadata.load_error:
                return f"VideoInfoCache(error={self.metadata.load_error!r})"
            return (f"VideoInfoCache({self.metadata.width}x{self.metadata.height}, "
                    f"{self.metadata.duration:.1f}s, {self.metadata.fps}fps)")
        return f"VideoInfoCache(not loaded: {self.video_path})"


# 글로벌 캐시 — 같은 영상 경로에 대해 중복 로드 방지
_global_cache: Dict[str, VideoInfoCache] = {}

def get_cached_video(video_path: str) -> VideoInfoCache:
    """
    영상 캐시 가져오기 (경로 기반 싱글턴)
    
    같은 경로의 영상은 한 번만 로드되고 이후 캐시된 결과를 반환합니다.
    
    Args:
        video_path: 영상 파일 경로
        
    Returns:
        VideoInfoCache 인스턴스
    """
    abs_path = str(Path(video_path).resolve())
    
    if abs_path not in _global_cache:
        _global_cache[abs_path] = VideoInfoCache(video_path)
    
    return _global_cache[abs_path]

def clear_video_cache():
    """전체 영상 캐시 초기화"""
    _global_cache.clear()
