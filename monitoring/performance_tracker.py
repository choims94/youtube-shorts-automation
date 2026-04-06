"""
성과 추적기

YouTube 영상의 성과를 실시간으로 모니터링하고
A/B/C 포맷별 성과를 비교 분석하는 모듈입니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from utils.retry import retry_with_backoff


def _parse_datetime_aware(dt_string: str) -> datetime:
    """ISO 형식 문자열을 timezone-aware datetime으로 안전하게 파싱"""
    dt_string = dt_string.replace('Z', '+00:00')
    parsed = datetime.fromisoformat(dt_string)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


class PerformanceTracker:
    """성과 추적기"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # YouTube API 설정
        api_key = os.getenv('YOUTUBE_API_KEY')
        if not api_key:
            raise ValueError("YOUTUBE_API_KEY 환경변수가 설정되지 않았습니다.")
        
        self.youtube = build('youtube', 'v3', developerKey=api_key)
        
        # 모니터링 설정
        self.monitoring_config = config.get('monitoring', {})
        
        # 성과 데이터 저장 디렉토리
        self.data_dir = Path('./logs/performance')
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # 추적 중인 영상들
        self.tracking_videos = self._load_tracking_videos()
        
        # 성과 통계
        self.performance_stats = {
            'total_videos': 0,
            'total_views': 0,
            'total_watch_time': 0,
            'avg_ctr': 0.0,
            'format_performance': {
                'format_a': {'videos': 0, 'avg_views': 0, 'avg_ctr': 0},
                'format_b': {'videos': 0, 'avg_views': 0, 'avg_ctr': 0},
                'format_c': {'videos': 0, 'avg_views': 0, 'avg_ctr': 0}
            }
        }
    
    def start_tracking(self, video_id: str, metadata: Dict[str, Any] = None) -> bool:
        """
        새 영상 추적 시작
        
        Args:
            video_id: YouTube 영상 ID
            metadata: 영상 메타데이터 (포맷, 업로드 날짜 등)
            
        Returns:
            추적 시작 성공 여부
        """
        self.logger.info(f"성과 추적 시작: {video_id}")
        
        try:
            # 영상 기본 정보 수집
            video_info = self._get_video_info(video_id)
            
            if not video_info:
                self.logger.error(f"영상 정보를 찾을 수 없음: {video_id}")
                return False
            
            # 추적 데이터 구성
            tracking_data = {
                'video_id': video_id,
                'title': video_info.get('title', ''),
                'published_at': video_info.get('publishedAt', ''),
                'format_type': metadata.get('format_type', 'unknown') if metadata else 'unknown',
                'tracking_started': datetime.now(timezone.utc).isoformat(),
                'performance_history': []
            }
            
            # 추적 목록에 추가
            self.tracking_videos[video_id] = tracking_data
            
            # 첫 번째 성과 데이터 수집
            self._collect_performance_data(video_id)
            
            # 파일에 저장
            self._save_tracking_videos()
            
            self.logger.info(f"추적 시작 완료: {video_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"추적 시작 실패: {e}")
            return False
    
    def update_all_tracking_videos(self) -> Dict[str, Any]:
        """
        모든 추적 중인 영상의 성과 업데이트
        
        Returns:
            업데이트 결과 요약
        """
        self.logger.info(f"전체 영상 성과 업데이트 시작 ({len(self.tracking_videos)}개)")
        
        update_results = {
            'updated_count': 0,
            'failed_count': 0,
            'total_videos': len(self.tracking_videos),
            'alerts': []
        }
        
        for video_id in list(self.tracking_videos.keys()):
            try:
                success = self._collect_performance_data(video_id)
                
                if success:
                    update_results['updated_count'] += 1
                    
                    # 성과 알림 확인
                    alerts = self._check_performance_alerts(video_id)
                    update_results['alerts'].extend(alerts)
                else:
                    update_results['failed_count'] += 1
                    
                # API 호출 제한 고려 (1초 대기)
                time.sleep(1)
                
            except Exception as e:
                self.logger.error(f"영상 {video_id} 업데이트 실패: {e}")
                update_results['failed_count'] += 1
        
        # 전체 통계 업데이트
        self._update_global_stats()
        
        # 결과 저장
        self._save_tracking_videos()
        
        self.logger.info(f"성과 업데이트 완료: {update_results['updated_count']}/{update_results['total_videos']}")
        
        return update_results
    
    def get_performance_report(self, 
                              days: int = 30,
                              format_type: str = None) -> Dict[str, Any]:
        """
        성과 리포트 생성
        
        Args:
            days: 분석 기간 (일)
            format_type: 특정 포맷 필터 (format_a/b/c)
            
        Returns:
            성과 리포트
        """
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=days)
        
        # 기간 내 영상 필터링
        filtered_videos = {}
        for video_id, data in self.tracking_videos.items():
            published_date = _parse_datetime_aware(data['published_at'])

            if start_date <= published_date <= end_date:
                if format_type is None or data.get('format_type') == format_type:
                    filtered_videos[video_id] = data
        
        # 리포트 생성
        report = {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': days
            },
            'filter': {
                'format_type': format_type
            },
            'summary': self._calculate_summary_stats(filtered_videos),
            'top_performers': self._get_top_performers(filtered_videos, limit=5),
            'format_comparison': self._compare_format_performance(filtered_videos),
            'recommendations': self._generate_recommendations(filtered_videos),
            'generated_at': datetime.now(timezone.utc).isoformat()
        }
        
        return report
    
    def _get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
        """YouTube API를 사용하여 영상 기본 정보 조회 (지수 백오프 재시도 포함)"""
        try:
            request = self.youtube.videos().list(
                part="snippet,statistics",
                id=video_id
            )

            response = retry_with_backoff(
                request.execute,
                max_retries=3,
                base_delay=1.0,
                retryable_exceptions=(HttpError,),
            )
            
            if response['items']:
                item = response['items'][0]
                return {
                    'title': item['snippet']['title'],
                    'publishedAt': item['snippet']['publishedAt'],
                    'viewCount': int(item['statistics'].get('viewCount', 0)),
                    'likeCount': int(item['statistics'].get('likeCount', 0)),
                    'commentCount': int(item['statistics'].get('commentCount', 0))
                }
            
            return None
            
        except HttpError as e:
            self.logger.error(f"YouTube API 오류: {e}")
            return None
    
    def _collect_performance_data(self, video_id: str) -> bool:
        """특정 영상의 성과 데이터 수집"""
        try:
            # 현재 통계 조회
            current_stats = self._get_video_info(video_id)
            
            if not current_stats:
                return False
            
            # 성과 데이터 구성
            performance_data = {
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'views': current_stats['viewCount'],
                'likes': current_stats['likeCount'],
                'comments': current_stats['commentCount'],
                'engagement_rate': self._calculate_engagement_rate(current_stats)
            }
            
            # 추가 메트릭 계산 (Analytics API 필요시)
            # 현재는 기본 데이터만 사용
            
            # 히스토리에 추가
            video_data = self.tracking_videos[video_id]
            video_data['performance_history'].append(performance_data)
            
            # 최신 데이터 업데이트
            video_data['latest_stats'] = current_stats
            video_data['last_updated'] = datetime.now(timezone.utc).isoformat()
            
            return True
            
        except Exception as e:
            self.logger.error(f"성과 데이터 수집 실패 ({video_id}): {e}")
            return False
    
    def _calculate_engagement_rate(self, stats: Dict[str, Any]) -> float:
        """참여율 계산 (좋아요 + 댓글) / 조회수"""
        views = stats.get('viewCount', 0)
        likes = stats.get('likeCount', 0)
        comments = stats.get('commentCount', 0)
        
        if views == 0:
            return 0.0
        
        return ((likes + comments) / views) * 100
    
    def _check_performance_alerts(self, video_id: str) -> List[Dict[str, Any]]:
        """성과 기반 알림 체크"""
        alerts = []
        video_data = self.tracking_videos[video_id]
        latest_stats = video_data.get('latest_stats', {})
        
        # 설정된 임계값들
        alert_config = self.monitoring_config.get('alerts', {})
        
        # 저조한 성과 알림
        if alert_config.get('low_performance', {}).get('enabled', False):
            views = latest_stats.get('viewCount', 0)
            threshold = alert_config['low_performance'].get('threshold_views', 100)
            hours_threshold = alert_config['low_performance'].get('threshold_hours', 24)
            
            published_time = _parse_datetime_aware(video_data['published_at'])
            hours_since_publish = (datetime.now(timezone.utc) - published_time).total_seconds() / 3600
            
            if hours_since_publish >= hours_threshold and views < threshold:
                alerts.append({
                    'type': 'low_performance',
                    'video_id': video_id,
                    'message': f"저조한 성과: {hours_since_publish:.1f}시간 후 {views}회 조회",
                    'severity': 'warning'
                })
        
        # 높은 성과 알림
        if latest_stats.get('viewCount', 0) > 1000:  # 임시 기준
            alerts.append({
                'type': 'high_performance',
                'video_id': video_id,
                'message': f"우수한 성과: {latest_stats['viewCount']}회 조회!",
                'severity': 'success'
            })
        
        return alerts
    
    def _update_global_stats(self):
        """전체 통계 업데이트"""
        total_videos = len(self.tracking_videos)
        total_views = 0
        format_stats = {
            'format_a': {'videos': 0, 'total_views': 0},
            'format_b': {'videos': 0, 'total_views': 0},
            'format_c': {'videos': 0, 'total_views': 0}
        }
        
        for video_data in self.tracking_videos.values():
            latest_stats = video_data.get('latest_stats', {})
            views = latest_stats.get('viewCount', 0)
            format_type = video_data.get('format_type', 'unknown')
            
            total_views += views
            
            if format_type in format_stats:
                format_stats[format_type]['videos'] += 1
                format_stats[format_type]['total_views'] += views
        
        # 평균 계산
        for format_type, stats in format_stats.items():
            if stats['videos'] > 0:
                stats['avg_views'] = stats['total_views'] / stats['videos']
            else:
                stats['avg_views'] = 0
        
        self.performance_stats = {
            'total_videos': total_videos,
            'total_views': total_views,
            'avg_views_per_video': total_views / total_videos if total_videos > 0 else 0,
            'format_performance': format_stats,
            'last_updated': datetime.now(timezone.utc).isoformat()
        }
    
    def _calculate_summary_stats(self, filtered_videos: Dict[str, Any]) -> Dict[str, Any]:
        """필터링된 영상들의 요약 통계 계산"""
        if not filtered_videos:
            return {
                'total_videos': 0,
                'total_views': 0,
                'avg_views': 0,
                'total_engagement': 0,
                'avg_engagement_rate': 0
            }
        
        total_views = 0
        total_engagement = 0
        engagement_rates = []
        
        for video_data in filtered_videos.values():
            latest_stats = video_data.get('latest_stats', {})
            views = latest_stats.get('viewCount', 0)
            likes = latest_stats.get('likeCount', 0)
            comments = latest_stats.get('commentCount', 0)
            
            total_views += views
            total_engagement += likes + comments
            
            if views > 0:
                engagement_rate = ((likes + comments) / views) * 100
                engagement_rates.append(engagement_rate)
        
        avg_engagement_rate = sum(engagement_rates) / len(engagement_rates) if engagement_rates else 0
        
        return {
            'total_videos': len(filtered_videos),
            'total_views': total_views,
            'avg_views': total_views / len(filtered_videos),
            'total_engagement': total_engagement,
            'avg_engagement_rate': avg_engagement_rate
        }
    
    def _get_top_performers(self, filtered_videos: Dict[str, Any], limit: int = 5) -> List[Dict[str, Any]]:
        """상위 성과 영상 목록"""
        video_list = []
        
        for video_id, video_data in filtered_videos.items():
            latest_stats = video_data.get('latest_stats', {})
            
            video_list.append({
                'video_id': video_id,
                'title': video_data.get('title', ''),
                'format_type': video_data.get('format_type', 'unknown'),
                'views': latest_stats.get('viewCount', 0),
                'engagement_rate': self._calculate_engagement_rate(latest_stats)
            })
        
        # 조회수 기준으로 정렬
        video_list.sort(key=lambda x: x['views'], reverse=True)
        
        return video_list[:limit]
    
    def _compare_format_performance(self, filtered_videos: Dict[str, Any]) -> Dict[str, Any]:
        """포맷별 성과 비교"""
        format_data = {}
        
        for video_data in filtered_videos.values():
            format_type = video_data.get('format_type', 'unknown')
            
            if format_type not in format_data:
                format_data[format_type] = {
                    'videos': [],
                    'total_views': 0,
                    'total_engagement': 0
                }
            
            latest_stats = video_data.get('latest_stats', {})
            views = latest_stats.get('viewCount', 0)
            likes = latest_stats.get('likeCount', 0)
            comments = latest_stats.get('commentCount', 0)
            
            format_data[format_type]['videos'].append(video_data)
            format_data[format_type]['total_views'] += views
            format_data[format_type]['total_engagement'] += likes + comments
        
        # 평균 계산
        comparison = {}
        for format_type, data in format_data.items():
            video_count = len(data['videos'])
            
            comparison[format_type] = {
                'video_count': video_count,
                'avg_views': data['total_views'] / video_count if video_count > 0 else 0,
                'avg_engagement': data['total_engagement'] / video_count if video_count > 0 else 0
            }
        
        return comparison
    
    def _generate_recommendations(self, filtered_videos: Dict[str, Any]) -> List[str]:
        """성과 기반 개선 권장사항 생성"""
        recommendations = []
        
        format_comparison = self._compare_format_performance(filtered_videos)
        
        if format_comparison:
            # 최고 성과 포맷 찾기
            best_format = max(format_comparison.keys(), 
                            key=lambda k: format_comparison[k]['avg_views'])
            best_avg_views = format_comparison[best_format]['avg_views']
            
            recommendations.append(f"가장 성과가 좋은 포맷: {best_format} (평균 {best_avg_views:.0f}회 조회)")
            
            # 저조한 포맷 개선 권장
            for format_type, stats in format_comparison.items():
                if stats['avg_views'] < best_avg_views * 0.5:  # 50% 이하 성과
                    recommendations.append(f"{format_type} 포맷 개선 필요 (평균 {stats['avg_views']:.0f}회 조회)")
        
        # 전반적 성과 권장사항
        total_videos = len(filtered_videos)
        if total_videos > 0:
            avg_views = sum(v.get('latest_stats', {}).get('viewCount', 0) for v in filtered_videos.values()) / total_videos
            
            if avg_views < 500:  # 임시 기준
                recommendations.append("전반적 조회수 향상을 위해 썸네일과 제목 최적화를 고려하세요.")
        
        return recommendations
    
    def _load_tracking_videos(self) -> Dict[str, Any]:
        """추적 중인 영상 데이터 로드"""
        tracking_file = self.data_dir / 'tracking_videos.json'
        
        if tracking_file.exists():
            try:
                with open(tracking_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.error(f"추적 데이터 로드 실패: {e}")
        
        return {}
    
    def _save_tracking_videos(self):
        """추적 중인 영상 데이터 저장"""
        tracking_file = self.data_dir / 'tracking_videos.json'
        
        try:
            with open(tracking_file, 'w', encoding='utf-8') as f:
                json.dump(self.tracking_videos, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.error(f"추적 데이터 저장 실패: {e}")
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """성과 통계 반환"""
        return self.performance_stats.copy()


if __name__ == "__main__":
    # 테스트 실행
    config = {
        'monitoring': {
            'alerts': {
                'low_performance': {
                    'enabled': True,
                    'threshold_views': 100,
                    'threshold_hours': 24
                }
            }
        }
    }
    
    tracker = PerformanceTracker(config)
    
    print("📊 성과 추적기 테스트")
    print("=" * 30)
    print(f"현재 추적 중인 영상 수: {len(tracker.tracking_videos)}")
    print(f"전체 통계: {tracker.get_performance_stats()}")
    
    # 더미 영상 ID로 테스트 (실제 환경에서는 실제 video_id 사용)
    # test_result = tracker.start_tracking("TEST_VIDEO_ID", {"format_type": "format_b"})
    # print(f"테스트 추적 시작: {'성공' if test_result else '실패'}")
    
    print("✅ 성과 추적기 초기화 완료")