"""
YouTube 업로더

YouTube Data API v3를 사용하여 영상을 자동으로 업로드하는 모듈입니다.
OAuth 2.0 인증과 메타데이터 최적화를 지원합니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
from datetime import datetime, timezone
import json

# Google API 라이브러리 (requirements.txt에 포함)
# 테스트 환경에서는 없을 수 있으므로 선택적 import
HAS_GOOGLE_API = False
try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    import pickle  # Google OAuth 토큰 캐싱에 필요 (google-auth-oauthlib 표준 패턴)
    HAS_GOOGLE_API = True
except ImportError:
    build = None           # type: ignore
    HttpError = None       # type: ignore
    InstalledAppFlow = None  # type: ignore
    Request = None         # type: ignore
    pickle = None          # type: ignore

from utils.retry import retry_with_backoff


class YouTubeUploader:
    """YouTube 업로더"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # YouTube API 설정
        self.api_service_name = "youtube"
        self.api_version = "v3"
        self.scopes = ["https://www.googleapis.com/auth/youtube.upload"]
        
        # 업로드 설정
        self.upload_config = config.get('upload', {}).get('youtube', {})
        
        # 인증 클라이언트 초기화
        self.youtube = self._authenticate()
        
        # 업로드 통계
        self.upload_stats = {
            'total_uploads': 0,
            'successful_uploads': 0,
            'failed_uploads': 0,
            'total_views': 0
        }
    
    def upload_video(self, 
                    video_path: str,
                    script_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        영상을 YouTube에 업로드
        
        Args:
            video_path: 업로드할 영상 파일 경로
            script_data: 스크립트 데이터 (메타데이터용)
            
        Returns:
            업로드 결과 (video_id, url 등)
        """
        self.logger.info(f"YouTube 업로드 시작: {video_path}")
        
        try:
            # 1. 메타데이터 준비
            metadata = self._prepare_metadata(script_data)
            
            # 2. 업로드 요청 구성
            body = {
                'snippet': {
                    'title': metadata['title'],
                    'description': metadata['description'],
                    'tags': metadata['tags'],
                    'categoryId': metadata['category_id']
                },
                'status': {
                    'privacyStatus': metadata['privacy_status'],
                    'selfDeclaredMadeForKids': False
                }
            }
            
            # 3. 업로드 실행
            if self.upload_config.get('auto_upload', False):
                # 자동 업로드 모드
                result = self._execute_upload(video_path, body)
            else:
                # 수동 승인 모드 (MVP)
                self.logger.info("수동 승인 모드 - 업로드 대기")
                result = self._request_manual_approval(video_path, metadata)
            
            if result:
                self._update_upload_stats(True)
                self.logger.info(f"업로드 성공: {result.get('video_id', 'N/A')}")
            else:
                self._update_upload_stats(False)
                self.logger.error("업로드 실패")
            
            return result
            
        except Exception as e:
            self.logger.error(f"YouTube 업로드 실패: {e}")
            self._update_upload_stats(False)
            return None
    
    def _authenticate(self):
        """YouTube API 인증 (Google API 없으면 None 반환 — 수동 모드 전용)"""
        if not HAS_GOOGLE_API:
            self.logger.debug("Google API 라이브러리 없음 — 수동 승인 모드만 사용 가능")
            return None
        
        try:
            credentials: Any = None
            # token.pickle은 사용자 홈 디렉토리의 .hermes에 저장 (절대 노출 안됨)
            token_dir = Path.home() / '.hermes' / 'youtube_oauth'
            token_dir.mkdir(parents=True, exist_ok=True)
            token_file = token_dir / 'token.pickle'
            
            # 저장된 토큰 로드
            if token_file.exists() and pickle is not None:
                with open(token_file, 'rb') as token:
                    credentials = pickle.load(token)
            
            # 토큰이 없거나 유효하지 않으면 재인증
            if not credentials or not credentials.valid:
                if credentials and credentials.expired and credentials.refresh_token:
                    if Request is not None:
                        credentials.refresh(Request())
                else:
                    # OAuth 2.0 플로우 실행
                    client_secrets = {
                        "web": {
                            "client_id": os.getenv('YOUTUBE_CLIENT_ID', ''),
                            "client_secret": os.getenv('YOUTUBE_CLIENT_SECRET', ''),
                            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                            "token_uri": "https://oauth2.googleapis.com/token"
                        }
                    }
                    
                    if InstalledAppFlow is not None:
                        flow = InstalledAppFlow.from_client_config(client_secrets, self.scopes)
                        credentials = flow.run_local_server(port=0)
                    else:
                        self.logger.warning("InstalledAppFlow 사용 불가")
                        return None
                
                # 토큰 저장 (권한 제한: 600)
                if pickle is not None:
                    with open(token_file, 'wb') as token:
                        pickle.dump(credentials, token)
                    try:
                        os.chmod(token_file, 0o600)  # 소유자만 읽기/쓰기
                    except OSError:
                        self.logger.warning(f"토큰 파일 권한 설정 실패: {token_file}")
            
            if build is not None:
                return build(self.api_service_name, self.api_version, credentials=credentials)
            return None
            
        except Exception as e:
            self.logger.error(f"YouTube 인증 실패: {e}")
            return None
    
    def _prepare_metadata(self, script_data: Dict[str, Any]) -> Dict[str, Any]:
        """업로드 메타데이터 준비"""
        # 제목 선택 (첫 번째 제목 사용)
        titles = script_data.get('titles', ['자동매매봇 개발일지'])
        title = titles[0] if titles else '자동매매봇 개발일지'
        
        # 설명 생성
        script = script_data.get('script', '')
        description = self._generate_description(script, script_data)
        
        # 태그 생성
        tags = self._generate_tags(script_data)
        
        return {
            'title': title[:100],  # YouTube 제한: 100자
            'description': description,
            'tags': tags,
            'category_id': str(self.upload_config.get('category_id', 27)),  # Education
            'privacy_status': self.upload_config.get('privacy', 'public')
        }
    
    def _generate_description(self, script: str, script_data: Dict[str, Any]) -> str:
        """영상 설명 생성"""
        description_parts = []
        
        # 영상 소개
        description_parts.append("🤖 자동매매봇 개발일지")
        description_parts.append("")
        
        # 스크립트 요약 (처음 200자)
        if script:
            summary = script[:200] + "..." if len(script) > 200 else script
            description_parts.append(f"📝 내용 요약:\n{summary}")
            description_parts.append("")
        
        # 면책 고지 (필수)
        description_parts.extend([
            "⚠️ 중요 안내:",
            "• 본 영상은 투자 조언이 아닌 개발 경험 공유입니다.",
            "• 모든 투자 결정은 개인의 책임입니다.",
            "• 실험적 프로젝트로 결과를 보장하지 않습니다.",
            ""
        ])
        
        # 해시태그
        description_parts.extend([
            "#자동매매 #알고리즘트레이딩 #파이썬 #개발",
            "#크립토 #바이낸스 #프로그래밍 #백테스트",
            ""
        ])
        
        # 채널 정보
        description_parts.extend([
            "📺 채널 구독과 좋아요는 큰 힘이 됩니다!",
            "💬 궁금한 점은 댓글로 남겨주세요.",
            ""
        ])
        
        return "\n".join(description_parts)
    
    def _generate_tags(self, script_data: Dict[str, Any]) -> List[str]:
        """태그 생성"""
        # 기본 태그
        base_tags = self.upload_config.get('default_tags', [])
        
        # 포맷별 추가 태그
        format_type = script_data.get('format_type', '')
        format_tags = {
            'format_a': ['실적공개', '수익률', '투명공개'],
            'format_b': ['교육', '기술설명', '알고리즘'],
            'format_c': ['실패분석', '디버깅', '개선']
        }
        
        additional_tags = format_tags.get(format_type, [])
        
        # 거래 관련 태그
        trading_stats = script_data.get('metadata', {}).get('trading_stats', {})
        if trading_stats.get('total_profit_pct', 0) > 0:
            additional_tags.append('수익')
        else:
            additional_tags.append('손실분석')
        
        # 중복 제거 후 반환 (최대 15개)
        all_tags = list(set(base_tags + additional_tags))
        return all_tags[:15]
    
    def _execute_upload(self, video_path: str, body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """실제 업로드 실행 (지수 백오프 재시도 포함)"""
        if self.youtube is None:
            self.logger.error("YouTube 클라이언트가 초기화되지 않음")
            return None
        
        try:
            from googleapiclient.http import MediaFileUpload

            media = MediaFileUpload(video_path, chunksize=-1, resumable=True)

            insert_request = self.youtube.videos().insert(
                part=",".join(body.keys()),
                body=body,
                media_body=media
            )

            response = retry_with_backoff(
                insert_request.execute,
                max_retries=3,
                base_delay=2.0,
                retryable_exceptions=(HttpError,),
            )

            video_id = response['id']
            video_url = f"https://www.youtube.com/watch?v={video_id}"

            return {
                'video_id': video_id,
                'url': video_url,
                'title': body['snippet']['title'],
                'uploaded_at': datetime.now(timezone.utc).isoformat()
            }

        except HttpError as e:
            self.logger.error(f"YouTube API 오류 (재시도 소진): {e}")
            return None
    
    def _request_manual_approval(self, video_path: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """수동 승인 요청 (MVP 모드)"""
        self.logger.info("수동 승인 대기 중...")
        self.logger.info(f"제목: {metadata['title']}")
        self.logger.info(f"파일: {video_path}")
        
        return {
            'video_id': 'manual_pending',
            'url': 'pending_approval',
            'title': metadata['title'],
            'status': 'manual_approval_required',
            'uploaded_at': datetime.now(timezone.utc).isoformat()
        }
    
    def _update_upload_stats(self, success: bool):
        """업로드 통계 업데이트"""
        self.upload_stats['total_uploads'] += 1
        
        if success:
            self.upload_stats['successful_uploads'] += 1
        else:
            self.upload_stats['failed_uploads'] += 1
    
    def test_connection(self) -> bool:
        """YouTube API 연결 테스트 (지수 백오프 재시도 포함)"""
        try:
            if self.youtube is None:
                self.logger.warning("YouTube 클라이언트 없음 — API 연결 테스트 생략")
                return False
            
            request = self.youtube.channels().list(part="snippet", mine=True)

            response = retry_with_backoff(
                request.execute,
                max_retries=3,
                base_delay=1.0,
                retryable_exceptions=(HttpError,),
            )

            if response.get('items'):
                self.logger.info("YouTube API 연결 테스트 성공")
                return True
            else:
                self.logger.error("YouTube 채널을 찾을 수 없습니다")
                return False

        except Exception as e:
            self.logger.error(f"YouTube API 연결 테스트 실패: {e}")
            return False
    
    def get_upload_stats(self) -> Dict[str, Any]:
        """업로드 통계 반환"""
        stats = self.upload_stats.copy()
        
        if stats['total_uploads'] > 0:
            stats['success_rate'] = stats['successful_uploads'] / stats['total_uploads']
        else:
            stats['success_rate'] = 0.0
        
        return stats


if __name__ == "__main__":
    # 테스트 실행
    config = {
        'upload': {
            'youtube': {
                'auto_upload': False,
                'privacy': 'public',
                'category_id': 27,
                'default_tags': ['자동매매', '개발', '파이썬']
            }
        }
    }
    
    uploader = YouTubeUploader(config)
    
    # 연결 테스트
    if uploader.test_connection():
        print("✅ YouTube API 연결 성공")
        print(f"📊 업로드 통계: {uploader.get_upload_stats()}")
    else:
        print("❌ YouTube API 연결 실패")
