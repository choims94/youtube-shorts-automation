"""
영상 합성기

MoviePy를 사용하여 스크립트 데이터를 기반으로 
YouTube Shorts 영상을 생성하는 모듈입니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
from datetime import datetime
import json

import numpy as np

# MoviePy는 실제 영상 생성 시에만 필요 (lazy import)
# 테스트 환경에서 moviepy가 없어도 모듈 import는 가능해야 함
HAS_MOVIEPY = False
try:
    from moviepy.editor import (
        VideoClip, AudioFileClip, CompositeVideoClip, ColorClip,
        ImageClip, TextClip
    )
    HAS_MOVIEPY = True
except ImportError:
    # 테스트 환경: mock으로 대체 가능
    VideoClip = None       # type: ignore
    AudioFileClip = None   # type: ignore
    CompositeVideoClip = None  # type: ignore
    ColorClip = None       # type: ignore
    ImageClip = None       # type: ignore
    TextClip = None        # type: ignore

from content_generation.tts_engine import TTSEngine
from utils.korean_font_manager import setup_korean_font, KoreanFontManager
from utils.korean_tts_optimizer import optimize_tts_text


class VideoComposer:
    """영상 합성기"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 영상 설정
        self.video_config = config.get('video_production', {})
        self.resolution = (
            self.video_config.get('resolution', {}).get('width', 1080),
            self.video_config.get('resolution', {}).get('height', 1920)
        )
        self.fps = self.video_config.get('resolution', {}).get('fps', 30)
        
        # FFmpeg 렌더링 설정 (고품질 + 빠른 인코딩)
        self.ffmpeg_config = self.video_config.get('ffmpeg', {})
        self.video_codec = self.ffmpeg_config.get('video_codec', 'libx264')
        self.audio_codec = self.ffmpeg_config.get('audio_codec', 'aac')
        self.video_bitrate = self.ffmpeg_config.get('video_bitrate', '8000k')  # 1080x1920 기준 충분
        self.audio_bitrate = self.ffmpeg_config.get('audio_bitrate', '192k')
        self.preset = self.ffmpeg_config.get('preset', 'medium')  # slow=작지만 느림, fast=크지만 빠름
        
        # 템플릿 설정
        self.template_config = self.video_config.get('templates', {})
        
        # 한국어 폰트 매니저 초기화
        self.font_manager = KoreanFontManager()
        self.korean_font = self.font_manager.detected_font or 'Apple SD Gothic Neo'
        
        # 출력 디렉토리
        self.output_dir = Path(os.getenv('OUTPUT_DIR', './output'))
        self.output_dir.mkdir(exist_ok=True)
        
        # 임시 디렉토리
        self.temp_dir = Path(os.getenv('TEMP_DIR', './temp'))
        self.temp_dir.mkdir(exist_ok=True)

        # TTS 엔진 초기화
        self.tts_engine = TTSEngine(config)
    
    def create_video(self, script_data: Dict[str, Any]) -> str:
        """
        스크립트 데이터를 기반으로 영상 생성
        
        Args:
            script_data: 스크립트 데이터
            
        Returns:
            생성된 영상 파일 경로
        """
        self.logger.info("영상 합성 시작")
        
        try:
            # 1. 음성 생성
            audio_path = self._generate_audio(script_data)
            
            # 2. 시각적 요소 생성
            background_clip = self._create_background()
            chart_clips = self._create_chart_overlays(script_data)
            text_clips = self._create_text_overlays(script_data)
            
            # 3. 음성 클립 로드
            audio_clip = AudioFileClip(audio_path)
            
            # 4. 영상 길이 결정 (음성 길이에 맞춤)
            duration = audio_clip.duration
            
            # 5. 배경 영상 길이 조정
            background_clip = background_clip.set_duration(duration)
            
            # 6. 모든 클립 합성
            final_clips = [background_clip] + chart_clips + text_clips
            final_video = CompositeVideoClip(final_clips, size=self.resolution)
            final_video = final_video.set_audio(audio_clip)
            
            # 7. 출력 파일 경로
            output_filename = f"shorts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
            output_path = self.output_dir / output_filename
            
            # 8. 영상 렌더링
            self.logger.info(f"영상 렌더링 시작: {output_path}")
            final_video.write_videofile(
                str(output_path),
                fps=self.fps,
                codec=self.video_codec,
                audio_codec=self.audio_codec,
                bitrate=self.video_bitrate,
                audio_bitrate=self.audio_bitrate,
                preset=self.preset,
                temp_audiofile=str(self.temp_dir / 'temp_audio.m4a'),
                remove_temp=True,
                verbose=False,
                logger=None
            )
            
            # 9. 리소스 정리
            audio_clip.close()
            final_video.close()
            for clip in final_clips:
                if hasattr(clip, 'close'):
                    clip.close()
            
            self.logger.info(f"영상 생성 완료: {output_path}")
            return str(output_path)
            
        except Exception as e:
            self.logger.error(f"영상 생성 실패: {e}")
            raise
    
    def _generate_audio(self, script_data: Dict[str, Any]) -> str:
        """TTSEngine을 사용하여 음성 생성"""
        script = script_data.get('script', '')

        if not script:
            raise ValueError("스크립트 텍스트가 비어있습니다")

        audio_filename = f"audio_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
        audio_path = str(self.temp_dir / audio_filename)

        self.logger.info(f"TTS 음성 생성 시작 (텍스트 길이: {len(script)}자)")

        # 한국어 TTS 발음 최적화
        optimized_script = optimize_tts_text(script)
        self.logger.info(f"TTS 텍스트 최적화 완료: {len(optimized_script)}자")

        result_path = self.tts_engine.generate_speech_sync(
            text=optimized_script,
            output_path=audio_path
        )

        if not result_path or not os.path.exists(result_path):
            raise RuntimeError("TTS 음성 생성 실패: 오디오 파일이 생성되지 않았습니다")

        self.logger.info(f"TTS 음성 생성 완료: {result_path}")
        return result_path
    
    def _hex_to_rgb(self, hex_color: str) -> tuple[int, int, int]:
        """hex 색상 코드를 RGB 튜플로 변환"""
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

    def _create_background(self) -> VideoClip:
        """배경 영상 생성"""
        bg_color_hex = self.template_config.get('background_color', '#1a1a2e')
        bg_color_rgb = self._hex_to_rgb(bg_color_hex)

        # 단색 배경 생성
        background = ColorClip(
            size=self.resolution,
            color=bg_color_rgb,
            duration=1  # 임시, 나중에 조정
        )

        return background
    
    def _create_chart_overlays(self, script_data: Dict[str, Any]) -> List[VideoClip]:
        """차트 오버레이 생성"""
        clips = []
        
        # 거래 데이터가 있으면 차트 생성
        trading_data = script_data.get('metadata', {}).get('trading_stats', {})
        
        if trading_data:
            chart_path = self._generate_profit_chart(trading_data)
            if chart_path:
                chart_clip = ImageClip(chart_path, duration=5).resize(0.6).set_position('center')
                clips.append(chart_clip)
        
        return clips
    
    def _create_text_overlays(self, script_data: Dict[str, Any]) -> List[VideoClip]:
        """텍스트 오버레이 생성 (한국어 폰트 적용)"""
        clips = []
        
        # 면책 고지 추가 (한국어 법적 용어 + 한국어 폰트 적용)
        from utils.korean_title_optimizer import KoreanLegalTerms
        disclaimer_text = KoreanLegalTerms.get_disclaimer("investment_advice")
        
        # 한국어 폰트 파일 경로 찾기 (우선 폰트 관리자, 폴백 폰트 이름)
        from utils.korean_font_manager import get_korean_font_path
        font_path = get_korean_font_path() or self.korean_font
        
        if HAS_MOVIEPY and TextClip is not None:
            disclaimer_clip = TextClip(
                disclaimer_text,
                fontsize=24,
                color='white',
                font=font_path
            ).set_position(('right', 'bottom')).set_duration(3)
            
            clips.append(disclaimer_clip)
            
            # 워터마크 추가
            watermark_text = script_data.get('metadata', {}).get('channel_name', '자동매매봇 개발일지')
            watermark_clip = TextClip(
                watermark_text,
                fontsize=20,
                color='white',
                font=font_path
            ).set_position(('left', 'bottom')).set_duration(5).set_opacity(0.7)
            
            clips.append(watermark_clip)
        
        return clips
    
    def _generate_profit_chart(self, trading_stats: Dict[str, Any]) -> Optional[str]:
        """수익률 차트 생성 (한국어 폰트 자동 설정)"""
        try:
            # 한국어 폰트 설정 (한 번만 실행)
            setup_korean_font()
            
            # 더미 데이터로 차트 생성
            profit_pct = trading_stats.get('total_profit_pct', 0)
            win_rate = trading_stats.get('win_rate', 0)
            
            fig, ax = plt.subplots(figsize=(8, 6))
            
            # 간단한 바 차트
            categories = ['일일수익률', '승률']
            values = [profit_pct, win_rate * 100]
            colors = ['green' if v > 0 else 'red' for v in values]
            
            ax.bar(categories, values, color=colors, alpha=0.7)
            ax.set_title('오늘의 거래 성과', fontsize=16, color='white')
            ax.set_ylabel('퍼센트 (%)', fontsize=12, color='white')
            
            # 스타일 설정
            fig.patch.set_facecolor('#1a1a2e')
            ax.set_facecolor('#1a1a2e')
            ax.tick_params(colors='white')
            
            # 저장
            chart_filename = f"chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            chart_path = self.temp_dir / chart_filename
            
            plt.savefig(chart_path, facecolor='#1a1a2e', bbox_inches='tight', dpi=150)
            plt.close()
            
            return str(chart_path)
            
        except Exception as e:
            self.logger.error(f"차트 생성 실패: {e}")
            return None
    
    def test_connection(self) -> bool:
        """영상 생성 환경 테스트"""
        try:
            # MoviePy 기본 기능 테스트
            test_clip = ColorClip(size=(100, 100), color=(255, 0, 0), duration=1)
            test_clip.close()
            
            self.logger.info("영상 제작 환경 테스트 성공")
            return True
            
        except Exception as e:
            self.logger.error(f"영상 제작 환경 테스트 실패: {e}")
            return False


if __name__ == "__main__":
    # 테스트 실행
    config = {
        'video_production': {
            'resolution': {'width': 1080, 'height': 1920, 'fps': 30},
            'templates': {'background_color': '#1a1a2e'}
        }
    }
    
    composer = VideoComposer(config)
    
    # 연결 테스트
    if composer.test_connection():
        print("✅ 영상 제작 환경 정상")
    else:
        print("❌ 영상 제작 환경 문제")