"""
TTS 엔진

Edge-TTS (무료)와 ElevenLabs (유료) TTS를 지원하는
음성 합성 엔진입니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
import asyncio
from typing import Dict, List, Optional, Any
from pathlib import Path
from datetime import datetime
import json

# Edge-TTS (무료)
import edge_tts

# ElevenLabs (유료, 선택적)
try:
    import elevenlabs
    ELEVENLABS_AVAILABLE = True
except ImportError:
    ELEVENLABS_AVAILABLE = False
    
# 오디오 처리
import pydub
from pydub import AudioSegment


class TTSEngine:
    """TTS 엔진"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # TTS 설정
        self.tts_config = config.get('tts', {})
        self.provider = self.tts_config.get('provider', 'edge')
        
        # 출력 디렉토리
        self.audio_dir = Path(os.getenv('TEMP_DIR', './temp/audio'))
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        
        # Edge-TTS 설정
        self.edge_config = self.tts_config.get('edge', {})
        self.edge_voice = self.edge_config.get('voice', 'ko-KR-SunHiNeural')
        
        # ElevenLabs 설정
        self.elevenlabs_config = self.tts_config.get('elevenlabs', {})
        self._setup_elevenlabs()
        
        # 생성 통계
        self.generation_stats = {
            'total_generated': 0,
            'edge_count': 0,
            'elevenlabs_count': 0,
            'total_cost': 0.0,
            'total_duration': 0.0
        }
    
    async def generate_speech(self, 
                            text: str,
                            output_path: str = None,
                            voice_settings: Dict[str, Any] = None) -> Optional[str]:
        """
        텍스트를 음성으로 변환
        
        Args:
            text: 변환할 텍스트
            output_path: 출력 파일 경로 (없으면 자동 생성)
            voice_settings: 음성 설정 오버라이드
            
        Returns:
            생성된 오디오 파일 경로
        """
        self.logger.info(f"{self.provider} TTS로 음성 생성 중... (텍스트 길이: {len(text)}자)")
        
        try:
            # 출력 경로 설정
            if not output_path:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                output_path = self.audio_dir / f"speech_{timestamp}.wav"
            
            # 프로바이더별 처리
            if self.provider == 'edge':
                result_path = await self._generate_with_edge(text, output_path, voice_settings)
            elif self.provider == 'elevenlabs' and ELEVENLABS_AVAILABLE:
                result_path = await self._generate_with_elevenlabs(text, output_path, voice_settings)
            else:
                raise ValueError(f"지원하지 않는 TTS 프로바이더: {self.provider}")
            
            if result_path:
                # 후처리 적용
                processed_path = self._post_process_audio(result_path)
                
                # 통계 업데이트
                self._update_stats()
                
                self.logger.info(f"음성 생성 완료: {processed_path}")
                return processed_path
            else:
                self.logger.error("음성 생성 실패")
                return None
                
        except Exception as e:
            self.logger.error(f"TTS 생성 실패: {e}")
            return None
    
    def generate_speech_sync(self, 
                           text: str,
                           output_path: str = None,
                           voice_settings: Dict[str, Any] = None) -> Optional[str]:
        """동기 버전의 음성 생성"""
        return asyncio.run(self.generate_speech(text, output_path, voice_settings))
    
    async def _generate_with_edge(self, 
                                 text: str,
                                 output_path: str,
                                 voice_settings: Dict[str, Any] = None) -> Optional[str]:
        """Edge-TTS로 음성 생성"""
        try:
            # 음성 설정
            voice = voice_settings.get('voice', self.edge_voice) if voice_settings else self.edge_voice
            rate = voice_settings.get('rate', self.edge_config.get('speed', '+0%')) if voice_settings else self.edge_config.get('speed', '+0%')
            pitch = voice_settings.get('pitch', self.edge_config.get('pitch', '+0Hz')) if voice_settings else self.edge_config.get('pitch', '+0Hz')
            
            # Edge-TTS 통신
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
            
            # 파일로 저장
            await communicate.save(str(output_path))
            
            self.logger.info(f"Edge-TTS 생성 완료: {output_path}")
            self.generation_stats['edge_count'] += 1
            
            return str(output_path)
            
        except Exception as e:
            self.logger.error(f"Edge-TTS 생성 실패: {e}")
            return None
    
    async def _generate_with_elevenlabs(self, 
                                       text: str,
                                       output_path: str,
                                       voice_settings: Dict[str, Any] = None) -> Optional[str]:
        """ElevenLabs로 음성 생성"""
        if not ELEVENLABS_AVAILABLE:
            raise ValueError("ElevenLabs가 설치되지 않았습니다.")
        
        try:
            # 음성 설정
            voice_id = voice_settings.get('voice_id', self.elevenlabs_config.get('voice_id')) if voice_settings else self.elevenlabs_config.get('voice_id')
            model = voice_settings.get('model', self.elevenlabs_config.get('model', 'eleven_multilingual_v2')) if voice_settings else self.elevenlabs_config.get('model', 'eleven_multilingual_v2')
            
            stability = self.elevenlabs_config.get('stability', 0.5)
            similarity_boost = self.elevenlabs_config.get('similarity_boost', 0.75)
            
            if not voice_id:
                raise ValueError("ElevenLabs voice_id가 설정되지 않았습니다.")
            
            # ElevenLabs API 호출
            audio_data = elevenlabs.generate(
                text=text,
                voice=voice_id,
                model=model,
                voice_settings=elevenlabs.VoiceSettings(
                    stability=stability,
                    similarity_boost=similarity_boost
                )
            )
            
            # 파일로 저장
            with open(output_path, 'wb') as f:
                f.write(audio_data)
            
            # 비용 계산 (대략적)
            char_count = len(text)
            estimated_cost = char_count * 0.0001  # 대략적 계산
            self.generation_stats['total_cost'] += estimated_cost
            self.generation_stats['elevenlabs_count'] += 1
            
            self.logger.info(f"ElevenLabs 생성 완료: {output_path} (비용: ${estimated_cost:.4f})")
            
            return str(output_path)
            
        except Exception as e:
            self.logger.error(f"ElevenLabs 생성 실패: {e}")
            return None
    
    def _post_process_audio(self, audio_path: str) -> str:
        """오디오 후처리"""
        try:
            # 오디오 로드
            audio = AudioSegment.from_file(audio_path)
            
            # 기본 후처리
            processed_audio = audio
            
            # 1. 볼륨 정규화 (최대 -3dB)
            peak = processed_audio.max_dBFS
            if peak > -3:
                processed_audio = processed_audio - (peak + 3)
            
            # 2. 무음 구간 제거 (시작/끝)
            processed_audio = processed_audio.strip_silence(silence_thresh=-40)
            
            # 3. 페이드 인/아웃 (부드러운 시작/끝)
            processed_audio = processed_audio.fade_in(100).fade_out(100)
            
            # 처리된 파일로 저장
            processed_path = audio_path.replace('.wav', '_processed.wav')
            processed_audio.export(processed_path, format="wav")
            
            # 원본 파일 삭제
            os.remove(audio_path)
            
            # 오디오 길이 통계 업데이트
            duration_seconds = len(processed_audio) / 1000.0
            self.generation_stats['total_duration'] += duration_seconds
            
            return processed_path
            
        except Exception as e:
            self.logger.error(f"오디오 후처리 실패: {e}")
            return audio_path  # 실패시 원본 반환
    
    def _setup_elevenlabs(self):
        """ElevenLabs 설정"""
        if ELEVENLABS_AVAILABLE and self.provider == 'elevenlabs':
            api_key = os.getenv('ELEVENLABS_API_KEY')
            if api_key:
                elevenlabs.set_api_key(api_key)
                self.logger.info("ElevenLabs API 키 설정 완료")
            else:
                self.logger.warning("ELEVENLABS_API_KEY 환경변수가 없습니다.")
    
    def _update_stats(self):
        """생성 통계 업데이트"""
        self.generation_stats['total_generated'] += 1
    
    def get_available_voices(self) -> Dict[str, List[Dict[str, str]]]:
        """사용 가능한 음성 목록 반환"""
        voices = {
            'edge': [
                {'id': 'ko-KR-SunHiNeural', 'name': 'SunHi (한국어, 여성)', 'gender': 'Female'},
                {'id': 'ko-KR-InJoonNeural', 'name': 'InJoon (한국어, 남성)', 'gender': 'Male'},
                {'id': 'ko-KR-BongJinNeural', 'name': 'BongJin (한국어, 남성)', 'gender': 'Male'},
                {'id': 'ko-KR-GookMinNeural', 'name': 'GookMin (한국어, 남성)', 'gender': 'Male'}
            ],
            'elevenlabs': []
        }
        
        # ElevenLabs 음성 목록 (API 키가 있을 때만)
        if ELEVENLABS_AVAILABLE and os.getenv('ELEVENLABS_API_KEY'):
            try:
                elevenlabs_voices = elevenlabs.voices()
                for voice in elevenlabs_voices:
                    voices['elevenlabs'].append({
                        'id': voice.voice_id,
                        'name': voice.name,
                        'description': getattr(voice, 'description', '')
                    })
            except Exception as e:
                self.logger.error(f"ElevenLabs 음성 목록 조회 실패: {e}")
        
        return voices
    
    def test_tts(self, test_text: str = "안녕하세요. 자동매매봇 TTS 테스트입니다.") -> bool:
        """TTS 기능 테스트"""
        try:
            result_path = self.generate_speech_sync(test_text)
            
            if result_path and os.path.exists(result_path):
                file_size = os.path.getsize(result_path)
                self.logger.info(f"TTS 테스트 성공: {result_path} ({file_size} bytes)")
                return True
            else:
                self.logger.error("TTS 테스트 실패: 파일 생성되지 않음")
                return False
                
        except Exception as e:
            self.logger.error(f"TTS 테스트 실패: {e}")
            return False
    
    def get_generation_stats(self) -> Dict[str, Any]:
        """생성 통계 반환"""
        stats = self.generation_stats.copy()
        
        if stats['total_generated'] > 0:
            stats['avg_duration'] = stats['total_duration'] / stats['total_generated']
            stats['avg_cost'] = stats['total_cost'] / stats['total_generated']
        else:
            stats['avg_duration'] = 0.0
            stats['avg_cost'] = 0.0
        
        return stats
    
    def cleanup_temp_files(self, older_than_hours: int = 24):
        """임시 오디오 파일 정리"""
        try:
            cutoff_time = datetime.now().timestamp() - (older_than_hours * 3600)
            deleted_count = 0
            
            for audio_file in self.audio_dir.glob("*.wav"):
                if audio_file.stat().st_mtime < cutoff_time:
                    audio_file.unlink()
                    deleted_count += 1
            
            self.logger.info(f"임시 오디오 파일 정리 완료: {deleted_count}개 삭제")
            
        except Exception as e:
            self.logger.error(f"임시 파일 정리 실패: {e}")


# 유틸리티 함수들
def estimate_speech_duration(text: str, wpm: int = 180) -> float:
    """텍스트의 예상 음성 길이 계산 (초)"""
    # 한국어 기준: 분당 약 180-220자 (평균 200자)
    char_count = len(text.replace(' ', '').replace('\n', ''))
    estimated_minutes = char_count / wpm
    return estimated_minutes * 60


def validate_script_for_tts(script: str) -> Dict[str, Any]:
    """TTS에 적합한 스크립트인지 검증"""
    issues = []
    suggestions = []
    
    # 길이 확인
    char_count = len(script.replace(' ', '').replace('\n', ''))
    if char_count > 2000:  # 너무 긴 스크립트
        issues.append("스크립트가 너무 깁니다 (2000자 초과)")
        suggestions.append("스크립트를 짧게 편집하세요")
    
    # 특수 문자 확인
    problematic_chars = ['@', '#', '&', '<', '>', '{', '}']
    found_chars = [char for char in problematic_chars if char in script]
    if found_chars:
        issues.append(f"TTS에 문제될 수 있는 특수문자: {', '.join(found_chars)}")
        suggestions.append("특수문자를 일반 문자로 대체하세요")
    
    # URL 확인
    if 'http' in script.lower():
        issues.append("URL이 포함되어 있습니다")
        suggestions.append("URL을 '웹사이트 주소' 등으로 대체하세요")
    
    return {
        'valid': len(issues) == 0,
        'issues': issues,
        'suggestions': suggestions,
        'estimated_duration': estimate_speech_duration(script),
        'character_count': char_count
    }


if __name__ == "__main__":
    # 테스트 실행
    import asyncio
    
    async def test():
        # 기본 Edge-TTS 설정
        config = {
            'tts': {
                'provider': 'edge',
                'edge': {
                    'voice': 'ko-KR-SunHiNeural',
                    'speed': '+0%',
                    'pitch': '+0Hz'
                }
            }
        }
        
        engine = TTSEngine(config)
        
        print("🎤 TTS 엔진 테스트")
        print("=" * 30)
        
        # 사용 가능한 음성 출력
        voices = engine.get_available_voices()
        print(f"Edge-TTS 음성 수: {len(voices['edge'])}개")
        print(f"ElevenLabs 음성 수: {len(voices['elevenlabs'])}개")
        
        # 텍스트 검증 테스트
        test_script = "안녕하세요! 오늘 자동매매봇의 RSI 전략에 대해 설명드리겠습니다."
        validation = validate_script_for_tts(test_script)
        print(f"\n스크립트 검증: {'✅ 통과' if validation['valid'] else '❌ 문제'}")
        print(f"예상 길이: {validation['estimated_duration']:.1f}초")
        
        # TTS 테스트
        success = engine.test_tts(test_script)
        print(f"TTS 생성: {'✅ 성공' if success else '❌ 실패'}")
        
        # 통계 출력
        stats = engine.get_generation_stats()
        print(f"\n📊 생성 통계:")
        print(f"  - 총 생성: {stats['total_generated']}개")
        print(f"  - Edge-TTS: {stats['edge_count']}개")
        print(f"  - 총 비용: ${stats['total_cost']:.4f}")
    
    # 실행
    asyncio.run(test())