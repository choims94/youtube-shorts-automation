"""
자동매매봇 API 클라이언트

실제 운영 중인 자동매매봇에서 거래 데이터를 수집하는 모듈입니다.
스토리텔링에 필요한 데이터를 구조화해서 제공합니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
import requests
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any
import json
from dataclasses import dataclass, asdict

from utils.retry import retry_with_backoff


@dataclass
class TradeData:
    """단일 거래 데이터"""
    timestamp: datetime
    pair: str
    side: str  # 'buy' or 'sell'
    entry_price: float
    exit_price: float
    quantity: float
    profit_loss: float
    profit_pct: float
    strategy: str
    duration_minutes: int
    
    def to_dict(self) -> dict:
        """딕셔너리로 변환 (JSON 직렬화용)"""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data


@dataclass
class DailyStats:
    """일일 통계"""
    date: datetime
    total_trades: int
    winning_trades: int
    losing_trades: int
    total_profit: float
    total_profit_pct: float
    win_rate: float
    max_profit: float
    max_loss: float
    strategies_used: List[str]
    
    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        data = asdict(self)
        data['date'] = self.date.date().isoformat()
        return data


class TradingBotAPI:
    """자동매매봇 API 클라이언트"""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.base_url = os.getenv('TRADING_BOT_API_URL', 'http://localhost:8000/api')
        self.api_key = os.getenv('TRADING_BOT_API_KEY', '')
        
        # API 헤더 설정
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        # Mock 데이터는 development/test 환경에서만 허용
        environment = os.getenv('ENVIRONMENT', 'development').lower()
        mock_requested = os.getenv('USE_MOCK_TRADING_DATA', 'false').lower() == 'true'

        if mock_requested and environment == 'production':
            self.logger.warning(
                "프로덕션 환경에서 mock 데이터 사용이 요청되었으나 무시됩니다. "
                "프로덕션에서는 실제 API만 사용합니다."
            )
            self.use_mock_data = False
        else:
            self.use_mock_data = mock_requested
    
    def get_latest_trading_data(self, days: int = 1) -> Dict[str, Any]:
        """
        최신 거래 데이터 수집
        
        Args:
            days: 수집할 일수 (기본 1일)
            
        Returns:
            스토리텔링용 거래 데이터
        """
        self.logger.info(f"최근 {days}일 거래 데이터 수집 중...")
        
        if self.use_mock_data:
            self.logger.info("Mock 모드 활성화 - Mock 데이터 반환")
            return self._get_mock_trading_data(days)

        # 실제 API 호출 (실패 시 예외를 호출자에게 전파)
        trades = self._fetch_recent_trades(days)
        daily_stats = self._calculate_daily_stats(trades)
        interesting_stories = self._find_interesting_stories(trades)

        return {
            'trades': [trade.to_dict() for trade in trades],
            'daily_stats': daily_stats.to_dict(),
            'interesting_stories': interesting_stories,
            'data_source': 'real_api',
            'collected_at': datetime.now(timezone.utc).isoformat()
        }
    
    def _fetch_recent_trades(self, days: int) -> List[TradeData]:
        """실제 거래 데이터 조회 (지수 백오프 재시도 포함)"""
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=days)

        params = {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'limit': 100
        }

        def _call_api() -> requests.Response:
            resp = requests.get(
                f"{self.base_url}/trades",
                headers=self.headers,
                params=params,
                timeout=30
            )
            resp.raise_for_status()
            return resp

        response = retry_with_backoff(
            _call_api,
            max_retries=3,
            base_delay=1.0,
            retryable_exceptions=(requests.ConnectionError, requests.Timeout),
        )
        trades_data = response.json()
        
        trades = []
        for trade_dict in trades_data.get('trades', []):
            trade = TradeData(
                timestamp=datetime.fromisoformat(trade_dict['timestamp']),
                pair=trade_dict['pair'],
                side=trade_dict['side'],
                entry_price=float(trade_dict['entry_price']),
                exit_price=float(trade_dict['exit_price']),
                quantity=float(trade_dict['quantity']),
                profit_loss=float(trade_dict['profit_loss']),
                profit_pct=float(trade_dict['profit_pct']),
                strategy=trade_dict['strategy'],
                duration_minutes=int(trade_dict['duration_minutes'])
            )
            trades.append(trade)
        
        return trades
    
    def _calculate_daily_stats(self, trades: List[TradeData]) -> DailyStats:
        """일일 통계 계산"""
        if not trades:
            return self._empty_daily_stats()
        
        # 가장 최근 날짜 기준
        latest_date = max(trade.timestamp for trade in trades).date()
        today_trades = [t for t in trades if t.timestamp.date() == latest_date]
        
        if not today_trades:
            return self._empty_daily_stats()
        
        winning_trades = [t for t in today_trades if t.profit_loss > 0]
        losing_trades = [t for t in today_trades if t.profit_loss <= 0]
        
        total_profit = sum(t.profit_loss for t in today_trades)
        total_profit_pct = sum(t.profit_pct for t in today_trades)
        
        strategies_used = list(set(t.strategy for t in today_trades))
        
        return DailyStats(
            date=datetime.combine(latest_date, datetime.min.time(), tzinfo=timezone.utc),
            total_trades=len(today_trades),
            winning_trades=len(winning_trades),
            losing_trades=len(losing_trades),
            total_profit=total_profit,
            total_profit_pct=total_profit_pct,
            win_rate=len(winning_trades) / len(today_trades),
            max_profit=max((t.profit_loss for t in winning_trades), default=0),
            max_loss=min((t.profit_loss for t in losing_trades), default=0),
            strategies_used=strategies_used
        )
    
    def _find_interesting_stories(self, trades: List[TradeData]) -> List[Dict[str, Any]]:
        """흥미로운 스토리 추출 (콘텐츠 소재)"""
        stories = []
        
        if not trades:
            return stories
        
        # 1. 가장 큰 수익 거래
        if trades:
            best_trade = max(trades, key=lambda t: t.profit_loss)
            if best_trade.profit_loss > 0:
                stories.append({
                    'type': 'best_profit',
                    'title': '오늘 가장 큰 수익',
                    'data': best_trade.to_dict(),
                    'story_hook': f"오늘 {best_trade.pair}에서 {best_trade.profit_pct:.1f}% 수익!"
                })
        
        # 2. 가장 큰 손실 거래
        worst_trade = min(trades, key=lambda t: t.profit_loss)
        if worst_trade.profit_loss < 0:
            stories.append({
                'type': 'biggest_loss',
                'title': '오늘 가장 아픈 손실',
                'data': worst_trade.to_dict(),
                'story_hook': f"아... {worst_trade.pair}에서 {abs(worst_trade.profit_pct):.1f}% 잃었네요"
            })
        
        # 3. 흥미로운 패턴들
        self._add_pattern_stories(trades, stories)
        
        return stories
    
    def _add_pattern_stories(self, trades: List[TradeData], stories: List[Dict]):
        """패턴 기반 스토리 추가"""
        # 연속 수익/손실
        if len(trades) >= 3:
            consecutive_wins = 0
            consecutive_losses = 0
            current_streak = 0
            
            for trade in sorted(trades, key=lambda t: t.timestamp):
                if trade.profit_loss > 0:
                    if current_streak >= 0:
                        current_streak += 1
                        consecutive_wins = max(consecutive_wins, current_streak)
                    else:
                        current_streak = 1
                else:
                    if current_streak <= 0:
                        current_streak -= 1
                        consecutive_losses = max(consecutive_losses, abs(current_streak))
                    else:
                        current_streak = -1
            
            if consecutive_wins >= 3:
                stories.append({
                    'type': 'winning_streak',
                    'title': '연승 행진',
                    'data': {'streak': consecutive_wins},
                    'story_hook': f"와! {consecutive_wins}연승 중이에요!"
                })
            
            elif consecutive_losses >= 3:
                stories.append({
                    'type': 'losing_streak',
                    'title': '연패의 늪',
                    'data': {'streak': consecutive_losses},
                    'story_hook': f"이상해... {consecutive_losses}연패 중..."
                })
    
    def _empty_daily_stats(self) -> DailyStats:
        """빈 일일 통계 반환"""
        return DailyStats(
            date=datetime.now(timezone.utc),
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            total_profit=0.0,
            total_profit_pct=0.0,
            win_rate=0.0,
            max_profit=0.0,
            max_loss=0.0,
            strategies_used=[]
        )
    
    def _get_mock_trading_data(self, days: int) -> Dict[str, Any]:
        """테스트용 Mock 데이터"""
        self.logger.info("Mock 거래 데이터 생성 중...")
        
        # 더미 거래 데이터 생성
        mock_trades = [
            TradeData(
                timestamp=datetime.now(timezone.utc) - timedelta(hours=2),
                pair="BTCUSDT",
                side="buy",
                entry_price=43500.0,
                exit_price=44100.0,
                quantity=0.1,
                profit_loss=60.0,
                profit_pct=1.38,
                strategy="RSI Divergence",
                duration_minutes=45
            ),
            TradeData(
                timestamp=datetime.now(timezone.utc) - timedelta(hours=4),
                pair="ETHUSDT", 
                side="sell",
                entry_price=2650.0,
                exit_price=2620.0,
                quantity=1.0,
                profit_loss=-30.0,
                profit_pct=-1.13,
                strategy="MACD Signal",
                duration_minutes=30
            ),
            TradeData(
                timestamp=datetime.now(timezone.utc) - timedelta(hours=6),
                pair="ADAUSDT",
                side="buy", 
                entry_price=0.485,
                exit_price=0.495,
                quantity=1000.0,
                profit_loss=10.0,
                profit_pct=2.06,
                strategy="Bollinger Bounce",
                duration_minutes=25
            )
        ]
        
        daily_stats = DailyStats(
            date=datetime.now(timezone.utc),
            total_trades=3,
            winning_trades=2,
            losing_trades=1,
            total_profit=40.0,
            total_profit_pct=2.31,
            win_rate=0.667,
            max_profit=60.0,
            max_loss=-30.0,
            strategies_used=["RSI Divergence", "MACD Signal", "Bollinger Bounce"]
        )
        
        interesting_stories = [
            {
                'type': 'best_profit',
                'title': '오늘 가장 큰 수익',
                'data': mock_trades[0].to_dict(),
                'story_hook': "오늘 BTCUSDT에서 1.38% 수익!"
            },
            {
                'type': 'algorithm_behavior',
                'title': '흥미로운 알고리즘 행동',
                'data': {'pattern': '3개 다른 전략 동시 활성화'},
                'story_hook': "어? 오늘 봇이 3가지 전략을 동시에 써네요?"
            }
        ]
        
        return {
            'trades': [trade.to_dict() for trade in mock_trades],
            'daily_stats': daily_stats.to_dict(),
            'interesting_stories': interesting_stories,
            'data_source': 'mock',
            'collected_at': datetime.now(timezone.utc).isoformat()
        }
    
    def test_connection(self) -> bool:
        """API 연결 테스트 (지수 백오프 재시도 포함)"""
        if self.use_mock_data:
            self.logger.info("Mock 모드 - 연결 테스트 생략")
            return True

        try:
            def _health_check() -> requests.Response:
                resp = requests.get(
                    f"{self.base_url}/health",
                    headers=self.headers,
                    timeout=10
                )
                resp.raise_for_status()
                return resp

            retry_with_backoff(
                _health_check,
                max_retries=3,
                base_delay=1.0,
                retryable_exceptions=(requests.ConnectionError, requests.Timeout),
            )
            self.logger.info("자동매매봇 API 연결 성공")
            return True

        except Exception as e:
            self.logger.error(f"API 연결 테스트 실패: {e}")
            return False


if __name__ == "__main__":
    # 테스트 실행
    api = TradingBotAPI()
    data = api.get_latest_trading_data()
    print(json.dumps(data, indent=2, ensure_ascii=False))