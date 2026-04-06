"""
지수 백오프 재시도 유틸리티

외부 API 호출 시 일시적 실패에 대한 재시도 로직을 제공합니다.
"""

import time
import logging
from typing import TypeVar, Callable, Tuple, Type

logger = logging.getLogger(__name__)

T = TypeVar('T')


def retry_with_backoff(
    fn: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    retryable_exceptions: Tuple[Type[BaseException], ...] = (Exception,),
) -> T:
    """
    지수 백오프로 함수를 재시도합니다.

    Args:
        fn: 실행할 함수 (인자 없음, 필요 시 lambda/partial 사용)
        max_retries: 최대 재시도 횟수
        base_delay: 기본 대기 시간 (초)
        max_delay: 최대 대기 시간 (초)
        retryable_exceptions: 재시도 대상 예외 타입들

    Returns:
        fn의 반환값

    Raises:
        마지막 시도에서 발생한 예외
    """
    last_exception: BaseException | None = None

    for attempt in range(max_retries + 1):
        try:
            return fn()
        except retryable_exceptions as e:
            last_exception = e
            if attempt == max_retries:
                logger.error(
                    f"최대 재시도 횟수 초과 ({max_retries}회): {e}"
                )
                raise

            delay = min(base_delay * (2 ** attempt), max_delay)
            logger.warning(
                f"시도 {attempt + 1}/{max_retries + 1} 실패: {e}. "
                f"{delay:.1f}초 후 재시도..."
            )
            time.sleep(delay)

    raise last_exception  # type: ignore[misc]
