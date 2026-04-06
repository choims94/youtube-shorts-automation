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

# OpenCV는 Ken Burns 효과용 (lazy import)
HAS_CV2 = False
try:
    import cv2
    HAS_CV2 = True
except ImportError:
    cv2 = None  # type: ignore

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
    
    # =========================================================================
    # Ken Burns 효과 (클래스 메서드)
    # =========================================================================

    def _apply_ken_burns_effect(
        self,
        image_path: str,
        duration: float,
        zoom_direction: str = "in",
    ) -> Optional[Any]:
        """
        Ken Burns 효과를 적용한 VideoClip 생성
        (줌인/줌아웃 부드러운 애니메이션)

        Args:
            image_path: 이미지 파일 경로
            duration: 효과 지속 시간 (초)
            zoom_direction: "in" 또는 "out"

        Returns:
            VideoClip (성공 시) 또는 None (실패 시)
        """
        if not HAS_CV2 or not HAS_MOVIEPY or cv2 is None:
            self.logger.warning("OpenCV 또는 MoviePy 없음 — Ken Burns 불가")
            return None

        image = cv2.imread(str(image_path))
        if image is None:
            self.logger.error(f"이미지 로드 실패: {image_path}")
            return None
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        if zoom_direction == "in":
            zoom_start, zoom_end = 1.0, 1.15
        else:
            zoom_start, zoom_end = 1.15, 1.0

        # Ken Burns 프레임 캐시
        frames = _ken_burns_compute_frames(image, duration, zoom_start, zoom_end, self.fps)

        def make_frame(t):
            idx = min(int(t * self.fps), len(frames) - 1)
            return frames[idx]

        clip = VideoClip(make_frame=make_frame, duration=duration)
        return clip

    def _frame_array_to_clip(self, frame: np.ndarray, duration: float) -> Optional[Any]:
        """numpy 배열 → 정적 VideoClip 변환"""
        if not HAS_MOVIEPY:
            return None

        def make_frame(t):
            return frame
        return VideoClip(make_frame=make_frame, duration=duration)

    # =========================================================================
    # AI 비주얼 파이프라인 통합 (주제 → 완성 영상)
    # =========================================================================

    def create_video_with_images(
        self,
        script: str,
        script_data: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        주제 기반 자동 영상 생성 파이프라인 (통합)

        1. VisualPlanner: 대본 분석 → 장면별 프롬프트
        2. ImageGenerator: Flux AI + Pexels 이미지 생성
        3. EffectSelector: 상황별 효과 적용
        4. MoviePy: 최종 렌더링
        """
        from video_production.visual_planner import VisualPlanner
        from video_production.image_generator import ImageGenerator
        from video_production.cost_tracker import CostTracker
        from video_production.effect_selector import EffectSelector, EffectType
        from video_production.mosaic_composer import DynamicMosaicComposer
        from pathlib import Path as _Path

        # AI 비주얼 설정 로드
        ai_config = self.video_config.get('ai_visuals', {})
        cost_config = ai_config.get('cost_control', {})

        # 초기화
        planner = VisualPlanner()
        cost_tracker = CostTracker(
            max_cost=cost_config.get('max_cost_per_video', 1.00),
            cost_per_image=cost_config.get('cost_per_flux_image', 0.04),
        )
        generator = ImageGenerator(
            pexels_api_key=os.getenv("PEXELS_API_KEY"),
        )
        effect_selector = EffectSelector()
        mosaic = DynamicMosaicComposer(self.resolution[0], self.resolution[1])

        self.logger.info("=== AI 비주얼 파이프라인 시작 ===")

        # 1. 대본 분석
        manifest = planner.create_manifest(script)
        segments = manifest["segments"]
        self.logger.info(f"장면 분석 완료: {len(segments)}개")

        # 2. 이미지 생성 (배치)
        image_dir = self.temp_dir / f"images_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        image_results = generator.generate_batch(segments, cost_tracker, str(image_dir))
        self.logger.info(f"이미지 생성 완료: {len(image_results)}장")

        # 3. 효과 적용 영상 클립 생성
        video_clips = []
        for seg_data, img_info in zip(segments, image_results):
            seg_type = seg_data["type"]
            img_path = img_info.get("image_path")

            if not img_path or not _Path(img_path).exists():
                continue

            effect = effect_selector.select(seg_type)
            params = effect_selector.get_params(effect)
            seg_dur = seg_data.get("estimated_duration", 3.0)

            if effect == EffectType.KEN_BURNS:
                clip = self._apply_ken_burns_effect(
                    img_path,
                    duration=seg_dur,
                    zoom_direction="in" if seg_type == "tension" else "out",
                )
                if clip:
                    video_clips.append(clip)
                else:
                    # Ken Burns 실패 시 정적 이미지로 Fallback
                    video_clips.append(ImageClip(img_path, duration=seg_dur))

            elif effect == EffectType.SLIDESHOW:
                video_clips.append(ImageClip(img_path, duration=seg_dur))

            elif effect == EffectType.MOSAIC:
                # 클라이맥스: 모든 이미지로 모자이크
                related = [
                    r["image_path"] for r in image_results
                    if r.get("image_path") and _Path(r["image_path"]).exists()
                ]
                frame = mosaic.compose(related, overlay_text=seg_data["text"][:30])
                clip = self._frame_array_to_clip(frame, duration=seg_dur)
                if clip:
                    video_clips.append(clip)
                else:
                    video_clips.append(ImageClip(img_path, duration=seg_dur))

        # 4. 음성 생성 및 합성
        audio_path = self._generate_audio(script_data or {"script": script})
        audio_clip = AudioFileClip(audio_path)
        total_duration = audio_clip.duration

        # 5. 영상 클립 연결
        if video_clips:
            from moviepy.editor import concatenate_videoclips
            main_video = concatenate_videoclips(video_clips, method="compose")
            if main_video.duration < total_duration:
                main_video = main_video.set_duration(total_duration)
            elif main_video.duration > total_duration:
                main_video = main_video.subclip(0, total_duration)
        else:
            main_video = self._create_background().set_duration(total_duration)

        # 6. 텍스트 오버레이 + 법적 고지
        text_clips = self._create_text_overlays({
            "script": script,
            "metadata": {"channel_name": "자동매매봇 개발일지"}
        })
        final_clips = [main_video] + text_clips

        final_video = CompositeVideoClip(final_clips, size=self.resolution)
        final_video = final_video.set_audio(audio_clip)

        # 7. 렌더링
        output_filename = f"shorts_ai_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        output_path = self.output_dir / output_filename

        self.logger.info(f"AI 비주얼 영상 렌더링: {output_path}")
        final_video.write_videofile(
            str(output_path),
            fps=self.fps,
            codec=self.video_codec,
            audio_codec=self.audio_codec,
            bitrate=self.video_bitrate,
            audio_bitrate=self.audio_bitrate,
            preset=self.preset,
            temp_audiofile=str(self.temp_dir / 'temp_audio_ai.m4a'),
            remove_temp=True,
            verbose=False,
            logger=None,
        )

        # 8. 리소스 정리
        audio_clip.close()
        final_video.close()

        self.logger.info(f"AI 비주얼 영상 생성 완료: {output_path}")
        self.logger.info(cost_tracker.get_report())
        return str(output_path)

    # =========================================================================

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


def _ken_burns_compute_frames(
    image_array: np.ndarray,
    duration: float,
    zoom_start: float = 1.0,
    zoom_end: float = 1.15,
    fps: int = 30,
) -> List[np.ndarray]:
    """
    Ken Burns 효과를 위한 프레임 배열 계산

    Args:
        image_array: 원본 이미지 (H, W, 3)
        duration: 효과 지속 시간 (초)
        zoom_start: 시작 확대율 (1.0 = 원본)
        zoom_end: 종료 확대율
        fps: 초당 프레임 수

    Returns:
        변환된 프레임 배열 목록 (각각 H, W, 3)
    """
    h, w = image_array.shape[:2]
    total_frames = int(duration * fps)
    frames = []

    for i in range(total_frames):
        t = i / total_frames  # 0.0 → 1.0
        t_smooth = t * t * (3 - 2 * t)  # ease-in-out

        zoom = zoom_start + (zoom_end - zoom_start) * t_smooth
        new_w = int(w * zoom)
        new_h = int(h * zoom)

        if zoom > 1.0:
            import cv2
            resized = cv2.resize(image_array, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            y0 = (new_h - h) // 2
            x0 = (new_w - w) // 2
            cropped = resized[y0:y0+h, x0:x0+w]
        else:
            cropped = image_array.copy()

        frames.append(cropped)

    return frames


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