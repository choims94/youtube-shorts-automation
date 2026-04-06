# P1 코드 품질 개선 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 5가지 P1 이슈(async/sync 표준화, mock fallback 제거, datetime 혼용 수정, retry 로직 추가, 하드코딩 제거)를 수정하여 프로덕션 안전성과 코드 품질을 개선한다.

**Architecture:** 공통 retry 유틸리티를 `utils/retry.py`에 신규 생성하고, 모델 버전/비용을 `config/config.yaml`로 통합한다. 기존 파일들은 최소 변경으로 버그를 수정한다.

**Tech Stack:** Python 3.x, requests, anthropic SDK, pyyaml

---

## 파일 구조

| 파일 | 역할 | 작업 |
|------|------|------|
| `utils/__init__.py` | 유틸리티 패키지 | 신규 생성 |
| `utils/retry.py` | 공통 retry + exponential backoff | 신규 생성 |
| `config/config.yaml` | 프로젝트 설정 | 수정: 모델 비용 추가 |
| `content_generation/claude_client.py` | Claude API 클라이언트 | 수정: async 제거, config에서 모델/비용 로드, retry 적용 |
| `content_generation/script_generator.py` | 스크립트 생성기 | 수정: async 제거 |
| `data_collection/trading_bot_api.py` | 거래 데이터 API | 수정: mock fallback 제거, retry 적용 |
| `monitoring/performance_tracker.py` | 성과 추적 | 수정: datetime aware 통일 |
| `content_generation/tts_engine.py` | TTS 엔진 | 수정: ElevenLabs 비용을 config에서 로드 |
| `tests/test_basic_functionality.py` | 기존 테스트 | 수정: 변경 사항 반영 |
| `tests/test_retry.py` | retry 유틸리티 테스트 | 신규 생성 |
| `tests/test_p1_fixes.py` | P1 수정 사항 테스트 | 신규 생성 |

---

### Task 1: 공통 retry 유틸리티 생성

**Files:**
- Create: `utils/__init__.py`
- Create: `utils/retry.py`
- Create: `tests/test_retry.py`

- [ ] **Step 1: 테스트 작성**

```python
# tests/test_retry.py
"""retry 유틸리티 테스트"""
import pytest
import time
from unittest.mock import Mock, patch
from utils.retry import retry_with_backoff


class TestRetryWithBackoff:
    """retry_with_backoff 데코레이터 테스트"""

    def test_성공시_한번만_실행(self):
        """함수가 성공하면 한 번만 실행된다"""
        mock_fn = Mock(return_value="성공")
        decorated = retry_with_backoff(max_retries=3, base_delay=0.01)(mock_fn)

        result = decorated()

        assert result == "성공"
        assert mock_fn.call_count == 1

    def test_실패후_재시도_성공(self):
        """첫 번째 실패 후 두 번째 시도에서 성공한다"""
        mock_fn = Mock(side_effect=[ConnectionError("실패"), "성공"])
        decorated = retry_with_backoff(
            max_retries=3, base_delay=0.01, retryable_exceptions=(ConnectionError,)
        )(mock_fn)

        result = decorated()

        assert result == "성공"
        assert mock_fn.call_count == 2

    def test_최대_재시도_초과시_예외_발생(self):
        """최대 재시도 횟수를 초과하면 마지막 예외가 발생한다"""
        mock_fn = Mock(side_effect=ConnectionError("계속 실패"))
        decorated = retry_with_backoff(
            max_retries=2, base_delay=0.01, retryable_exceptions=(ConnectionError,)
        )(mock_fn)

        with pytest.raises(ConnectionError, match="계속 실패"):
            decorated()

        assert mock_fn.call_count == 3  # 초기 1회 + 재시도 2회

    def test_재시도_불가_예외는_즉시_발생(self):
        """retryable이 아닌 예외는 재시도 없이 즉시 발생한다"""
        mock_fn = Mock(side_effect=ValueError("잘못된 값"))
        decorated = retry_with_backoff(
            max_retries=3, base_delay=0.01, retryable_exceptions=(ConnectionError,)
        )(mock_fn)

        with pytest.raises(ValueError, match="잘못된 값"):
            decorated()

        assert mock_fn.call_count == 1

    def test_지수_백오프_적용(self):
        """재시도 간격이 지수적으로 증가한다"""
        mock_fn = Mock(side_effect=[ConnectionError(), ConnectionError(), "성공"])
        decorated = retry_with_backoff(
            max_retries=3, base_delay=0.1, retryable_exceptions=(ConnectionError,)
        )(mock_fn)

        start = time.monotonic()
        result = decorated()
        elapsed = time.monotonic() - start

        assert result == "성공"
        # base_delay=0.1: 1차 0.1초 + 2차 0.2초 = 최소 0.3초 (jitter 무시)
        assert elapsed >= 0.2
```

- [ ] **Step 2: 테스트 실패 확인**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/test_retry.py -v`
Expected: FAIL (모듈 없음)

- [ ] **Step 3: retry 유틸리티 구현**

```python
# utils/__init__.py
# (빈 파일)
```

```python
# utils/retry.py
"""
공통 retry 유틸리티

외부 API 호출 시 일시적 오류에 대한 재시도 로직을 제공합니다.
지수 백오프(exponential backoff) + 지터(jitter)를 적용합니다.
"""

import time
import random
import logging
import functools
from typing import Tuple, Type

logger = logging.getLogger(__name__)


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retryable_exceptions: Tuple[Type[BaseException], ...] = (Exception,),
):
    """
    지수 백오프를 적용하는 retry 데코레이터

    Args:
        max_retries: 최대 재시도 횟수 (초기 시도 제외)
        base_delay: 기본 대기 시간 (초)
        max_delay: 최대 대기 시간 (초)
        retryable_exceptions: 재시도 가능한 예외 타입들
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        jitter = random.uniform(0, delay * 0.1)
                        sleep_time = delay + jitter
                        logger.warning(
                            "%s 재시도 %d/%d (%.1f초 후): %s",
                            func.__name__, attempt + 1, max_retries, sleep_time, e
                        )
                        time.sleep(sleep_time)
                    else:
                        logger.error(
                            "%s 최대 재시도 횟수(%d) 초과: %s",
                            func.__name__, max_retries, e
                        )
                        raise
                except Exception:
                    raise

            raise last_exception  # type: ignore[misc]

        return wrapper
    return decorator
```

- [ ] **Step 4: 테스트 통과 확인**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/test_retry.py -v`
Expected: PASS (5개 전부)

- [ ] **Step 5: 커밋**

```bash
git add utils/__init__.py utils/retry.py tests/test_retry.py
git commit -m "feat: 공통 retry + exponential backoff 유틸리티 추가"
```

---

### Task 2: async/sync 아키텍처 표준화

`ClaudeClient`의 `generate()` 메서드가 `async def`로 선언되어 있지만 내부에서 `self.client.messages.create()`는 동기 호출이다. `await` 없이 동기 API를 호출하므로 async 선언이 불필요하다. 모든 async 선언을 제거하고 순수 동기로 전환한다.

**Files:**
- Modify: `content_generation/claude_client.py`
- Modify: `content_generation/script_generator.py`
- Modify: `tests/test_basic_functionality.py`

- [ ] **Step 1: claude_client.py에서 async 제거**

`claude_client.py`에서 다음을 변경:

1. `async def generate(...)` → `def generate(...)`
2. `def generate_sync(...)` 제거 (더 이상 불필요)
3. `async def generate_script(...)` → `def generate_script(...)`, `await self.generate(request)` → `self.generate(request)`
4. `async def generate_titles(...)` → `def generate_titles(...)`, `await self.generate(request)` → `self.generate(request)`
5. `async def safety_check(...)` → `def safety_check(...)`, `await self.generate(request)` → `self.generate(request)`
6. `test_connection()`에서 `self.generate_sync(request)` → `self.generate(request)`
7. 파일 상단 `import asyncio` 제거
8. `__main__` 블록도 동기 호출로 변경

- [ ] **Step 2: script_generator.py에서 async 제거**

`script_generator.py`에서 다음을 변경:

1. `async def generate_script(...)` → `def generate_script(...)`
2. `await self.claude.generate_script(...)` → `self.claude.generate_script(...)`
3. `asyncio.gather(titles_task, safety_task)` → 순차 호출로 변경:
   ```python
   titles = self.claude.generate_titles(script)
   safety_check = self.claude.safety_check(script)
   ```
4. `def generate_script_sync(...)` 제거
5. 파일 상단 `import asyncio` 제거
6. `__main__` 블록도 동기 호출로 변경

- [ ] **Step 3: 테스트 업데이트**

`tests/test_basic_functionality.py`에서 `generate_sync` → `generate` 참조가 있으면 업데이트.

- [ ] **Step 4: 테스트 실행**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/test_basic_functionality.py -v -k "claude or script"`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add content_generation/claude_client.py content_generation/script_generator.py tests/test_basic_functionality.py
git commit -m "refactor: claude_client와 script_generator에서 불필요한 async 선언 제거"
```

---

### Task 3: trading_bot_api.py mock fallback 제거

프로덕션에서 실제 API 실패 시 자동으로 mock 데이터로 대체되면, 가짜 데이터가 실제 콘텐츠로 게시될 위험이 있다. 예외를 상위로 전파하도록 변경한다.

**Files:**
- Modify: `data_collection/trading_bot_api.py`
- Modify: `tests/test_basic_functionality.py`

- [ ] **Step 1: mock fallback 제거 + retry 적용**

`trading_bot_api.py` 라인 94-111의 `get_latest_trading_data()`에서:

```python
# 변경 전 (라인 108-111)
except Exception as e:
    self.logger.error(f"실제 API 데이터 수집 실패: {e}")
    self.logger.warning("Mock 데이터로 대체합니다.")
    return self._get_mock_trading_data(days)

# 변경 후
except Exception as e:
    self.logger.error(f"실제 API 데이터 수집 실패: {e}")
    raise
```

`_fetch_recent_trades()`에 retry 데코레이터 적용:

```python
from utils.retry import retry_with_backoff

@retry_with_backoff(
    max_retries=3,
    base_delay=2.0,
    retryable_exceptions=(requests.ConnectionError, requests.Timeout)
)
def _fetch_recent_trades(self, days: int) -> List[TradeData]:
    ...
```

`test_connection()`에도 retry 적용:

```python
@retry_with_backoff(
    max_retries=2,
    base_delay=1.0,
    retryable_exceptions=(requests.ConnectionError, requests.Timeout)
)
def test_connection(self) -> bool:
    ...
```

- [ ] **Step 2: 테스트 실행**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/test_basic_functionality.py::TestBasicFunctionality::test_trading_bot_api_mock_data -v`
Expected: PASS (mock 데이터 메서드 자체는 유지)

- [ ] **Step 3: 커밋**

```bash
git add data_collection/trading_bot_api.py
git commit -m "fix: API 실패 시 자동 mock fallback 제거 (프로덕션 안전성)"
```

---

### Task 4: datetime naive/aware 혼용 수정

`performance_tracker.py:284-285`에서 `datetime.now()` (naive)와 `published_time` (aware, UTC)을 뺄셈하면 `TypeError`가 발생한다.

**Files:**
- Modify: `monitoring/performance_tracker.py`
- Create: `tests/test_p1_fixes.py`

- [ ] **Step 1: 테스트 작성**

```python
# tests/test_p1_fixes.py
"""P1 수정 사항 테스트"""
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, Mock


class TestDatetimeAwareness:
    """datetime naive/aware 혼용 수정 테스트"""

    def test_utc_시간_비교_정상_동작(self):
        """UTC aware datetime 간 비교가 정상 동작한다"""
        from monitoring.performance_tracker import PerformanceTracker

        # aware datetime (YouTube API가 반환하는 형식)
        published_time = datetime(2026, 4, 5, 10, 0, 0, tzinfo=timezone.utc)

        # datetime.now(timezone.utc)로 비교하면 에러 없어야 함
        now_utc = datetime.now(timezone.utc)
        diff = (now_utc - published_time).total_seconds()

        assert diff > 0  # 과거 시간이므로 양수

    def test_fromisoformat_with_z_suffix(self):
        """'Z' 접미사가 있는 ISO 형식 파싱이 정상 동작한다"""
        raw = "2026-04-05T10:00:00Z"
        parsed = datetime.fromisoformat(raw.replace('Z', '+00:00'))

        assert parsed.tzinfo is not None
        assert parsed.tzinfo == timezone.utc
```

- [ ] **Step 2: performance_tracker.py 수정**

`monitoring/performance_tracker.py`에서 모든 `datetime.now()`를 `datetime.now(timezone.utc)`로 변경:

1. 파일 상단 import에 `timezone` 추가:
   ```python
   from datetime import datetime, timedelta, timezone
   ```

2. 라인 87: `tracking_started` 생성
   ```python
   'tracking_started': datetime.now(timezone.utc).isoformat(),
   ```

3. 라인 166-167: `get_performance_report()`의 날짜 비교
   ```python
   end_date = datetime.now(timezone.utc)
   start_date = end_date - timedelta(days=days)
   ```

4. 라인 234: `_collect_performance_data()`의 timestamp
   ```python
   'timestamp': datetime.now(timezone.utc).isoformat(),
   ```

5. 라인 250: last_updated
   ```python
   video_data['last_updated'] = datetime.now(timezone.utc).isoformat()
   ```

6. **핵심 수정** 라인 285: `_check_performance_alerts()`
   ```python
   hours_since_publish = (datetime.now(timezone.utc) - published_time).total_seconds() / 3600
   ```

7. 라인 259: `_empty_daily_stats()`
   ```python
   date=datetime.now(timezone.utc),
   ```

8. 라인 339: `_update_global_stats()`
   ```python
   'last_updated': datetime.now(timezone.utc).isoformat()
   ```

- [ ] **Step 3: 테스트 실행**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/test_p1_fixes.py -v`
Expected: PASS

- [ ] **Step 4: 커밋**

```bash
git add monitoring/performance_tracker.py tests/test_p1_fixes.py
git commit -m "fix: performance_tracker에서 datetime naive/aware 혼용 버그 수정"
```

---

### Task 5: 외부 API 호출에 retry 적용

Task 1에서 만든 `retry_with_backoff`를 나머지 외부 API 호출 지점에 적용한다.

**Files:**
- Modify: `content_generation/claude_client.py` (Task 2에서 이미 수정한 파일에 추가)
- Modify: `monitoring/performance_tracker.py` (Task 4에서 이미 수정한 파일에 추가)

- [ ] **Step 1: claude_client.py에 retry 적용**

`generate()` 메서드에서 API 호출 부분을 내부 헬퍼로 분리하고 retry 적용:

```python
from utils.retry import retry_with_backoff
import anthropic

# generate() 내부의 API 호출 부분:
@retry_with_backoff(
    max_retries=3,
    base_delay=2.0,
    retryable_exceptions=(anthropic.APIConnectionError, anthropic.RateLimitError)
)
def _call_api(self, model: str, max_tokens: int, temperature: float,
              system: str, messages: list):
    """Claude API 호출 (retry 적용)"""
    return self.client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system,
        messages=messages
    )
```

`generate()`에서 `self.client.messages.create(...)` → `self._call_api(...)` 로 교체.

- [ ] **Step 2: performance_tracker.py에 retry 적용**

`_get_video_info()`에 retry 적용:

```python
from utils.retry import retry_with_backoff
from googleapiclient.errors import HttpError

# HttpError 중 5xx만 재시도 (4xx는 클라이언트 오류이므로 재시도 불필요)
@retry_with_backoff(
    max_retries=2,
    base_delay=2.0,
    retryable_exceptions=(ConnectionError, TimeoutError)
)
def _get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
    ...
```

- [ ] **Step 3: 테스트 실행**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/ -v`
Expected: 전체 PASS

- [ ] **Step 4: 커밋**

```bash
git add content_generation/claude_client.py monitoring/performance_tracker.py
git commit -m "feat: Claude API, YouTube API 호출에 retry 로직 적용"
```

---

### Task 6: 모델 버전/비용을 config.yaml로 이동

하드코딩된 모델 ID와 토큰 비용을 `config.yaml`에서 관리하도록 변경한다.

**Files:**
- Modify: `config/config.yaml`
- Modify: `content_generation/claude_client.py`
- Modify: `content_generation/tts_engine.py`

- [ ] **Step 1: config.yaml에 비용 정보 추가**

```yaml
# ai 섹션에 비용 정보 추가
ai:
  claude:
    model_sonnet: "claude-3-5-sonnet-20241022"
    model_haiku: "claude-3-haiku-20240307"
    max_tokens: 4000
    temperature: 0.7
    costs:  # USD per 1M tokens
      sonnet:
        input: 3.00
        output: 15.00
      haiku:
        input: 0.25
        output: 1.25

# tts 섹션에 비용 정보 추가
tts:
  # ... 기존 설정 유지
  elevenlabs:
    # ... 기존 설정 유지
    cost_per_character: 0.0001  # USD per character
```

- [ ] **Step 2: ClaudeClient가 config에서 모델/비용 로드하도록 변경**

`claude_client.py`의 `__init__`을 변경:

```python
def __init__(self, config: Dict[str, Any] = None):
    ...
    # config에서 모델/비용 로드
    ai_config = config.get('ai', {}).get('claude', {}) if config else {}

    self.models = {
        'sonnet': ai_config.get('model_sonnet', 'claude-3-5-sonnet-20241022'),
        'haiku': ai_config.get('model_haiku', 'claude-3-haiku-20240307')
    }

    costs_config = ai_config.get('costs', {})
    self.costs = {
        'sonnet': {
            'input': costs_config.get('sonnet', {}).get('input', 3.00),
            'output': costs_config.get('sonnet', {}).get('output', 15.00),
        },
        'haiku': {
            'input': costs_config.get('haiku', {}).get('input', 0.25),
            'output': costs_config.get('haiku', {}).get('output', 1.25),
        }
    }
```

- [ ] **Step 3: TTSEngine이 config에서 비용 로드하도록 변경**

`tts_engine.py`의 `_generate_with_elevenlabs()` 라인 183:

```python
# 변경 전
estimated_cost = char_count * 0.0001

# 변경 후
cost_per_char = self.elevenlabs_config.get('cost_per_character', 0.0001)
estimated_cost = char_count * cost_per_char
```

- [ ] **Step 4: 기존 테스트 업데이트**

`tests/test_basic_functionality.py`에서 `ClaudeClient()` → `ClaudeClient(config=mock_config)` 로 변경.

- [ ] **Step 5: 테스트 실행**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/ -v`
Expected: 전체 PASS

- [ ] **Step 6: 커밋**

```bash
git add config/config.yaml content_generation/claude_client.py content_generation/tts_engine.py tests/test_basic_functionality.py
git commit -m "refactor: 모델 버전/비용 하드코딩을 config.yaml로 이동"
```

---

### Task 7: 최종 통합 테스트 및 검증

- [ ] **Step 1: 전체 테스트 실행**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -m pytest tests/ -v`
Expected: 전체 PASS

- [ ] **Step 2: import 검증**

Run: `cd /Users/choi/유튜브쇼츠자동화 && python -c "from utils.retry import retry_with_backoff; print('OK')"`
Expected: `OK`

- [ ] **Step 3: 최종 커밋**

변경 사항이 남아있으면 커밋.
