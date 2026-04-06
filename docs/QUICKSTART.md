# 🚀 Quick Start Guide

유튜브 쇼츠 자동화 프로젝트를 빠르게 시작하는 가이드입니다.

## 📋 사전 준비

### 1. Python 환경 (Python 3.11+ 권장)
```bash
python --version  # 3.11 이상 확인
```

### 2. FFmpeg 설치 (영상 처리용)
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt-get install ffmpeg

# Windows
# https://ffmpeg.org/download.html에서 다운로드
```

### 3. 필요한 API 키들
- **Anthropic API Key** (Claude): https://console.anthropic.com/
- **YouTube Data API Key**: https://console.cloud.google.com/apis/
- **바이낸스 API Key** (선택적): https://www.binance.com/

## ⚡ 5분 설정

### 1. 프로젝트 클론 및 환경 설정
```bash
cd /Users/choi/유튜브쇼츠자동화
python -m venv venv
source venv/bin/activate  # Mac/Linux
# 또는 venv\Scripts\activate  # Windows
```

### 2. 패키지 설치
```bash
pip install -r requirements.txt
```

### 3. 환경변수 설정
```bash
cp .env.example .env
# .env 파일을 열어서 API 키들 입력
```

**필수 환경변수**:
```bash
ANTHROPIC_API_KEY=your_anthropic_api_key_here
YOUTUBE_API_KEY=your_youtube_api_key_here
YOUTUBE_CLIENT_ID=your_youtube_client_id_here
YOUTUBE_CLIENT_SECRET=your_youtube_client_secret_here
```

### 4. 설정 파일 확인
```bash
# config/config.yaml 파일에서 기본 설정 확인
# 필요시 포맷, TTS 설정 등 수정
```

## 🧪 첫 번째 테스트

### 1. 시스템 테스트
```bash
python main.py --mode test
```

**예상 결과**:
```
✅ 모든 테스트 통과!
1. 설정 검증... ✅
2. API 연결 테스트... ✅  
3. 대본 생성 테스트... ✅
```

### 2. 대본 생성 테스트
```bash
python main.py --mode generate --format format_b
```

**예상 결과**:
```
✅ 대본 생성 완료!
📝 대본: 오늘은 RSI 지표에 대해 설명드릴게요...
```

## 📝 첫 번째 스크립트 생성

### 교육형 포맷으로 시작 (가장 안전)
```bash
python main.py --mode generate --format format_b --debug
```

생성된 스크립트는 다음을 포함합니다:
- ✅ 교육적 내용 (알고리즘 설명)
- ✅ 법적 안전 문구
- ✅ 적절한 길이 (45-60초)
- ✅ 자연스러운 한국어

## 🎬 첫 번째 영상 제작 (수동)

### 1. 영상 제작 테스트 (실제 파일 생성하지 않음)
```bash
python main.py --mode video --format format_b --dry-run
```

### 2. 실제 영상 제작
```bash
python main.py --mode video --format format_b
```

**참고**: 실제 영상 제작에는 5-15분 소요됩니다.

## 🔍 품질 검수

자동으로 7항목 체크리스트가 실행됩니다:

### 자동 검증 (4항목)
- ✅ 영상 길이 (30-90초)
- ✅ 해상도 (1080x1920)
- ✅ 면책 고지 포함
- ✅ 금지 표현 없음

### 인간 검수 (3항목)
터미널에서 대화형으로 진행:
1. 음성-영상 싱크 확인
2. 교육적 가치 포함 여부
3. 클릭베이트 수준 적절성

## 📊 성과 모니터링

### 기본 통계 확인
```bash
python -c "
from monitoring.performance_tracker import PerformanceTracker
tracker = PerformanceTracker({})
print(tracker.get_performance_stats())
"
```

## 🚨 문제 해결

### 자주 발생하는 문제들

#### 1. Claude API 오류
```
Error: ANTHROPIC_API_KEY 환경변수가 설정되지 않았습니다.
```
**해결**: `.env` 파일에 `ANTHROPIC_API_KEY=sk-...` 추가

#### 2. FFmpeg 없음 오류
```
Error: ffmpeg not found
```
**해결**: FFmpeg 설치 (위의 사전 준비 참조)

#### 3. YouTube API 인증 오류
```
Error: YouTube API 연결 실패
```
**해결**: Google Cloud Console에서 YouTube Data API 활성화 및 OAuth 설정

#### 4. 영상 렌더링 실패
```
Error: 영상 생성 실패
```
**해결**: 
- 충분한 디스크 공간 확보
- temp/ 디렉토리 쓰기 권한 확인
- 메모리 부족시 다른 프로그램 종료

## 📈 단계별 발전 경로

### Phase 1: MVP (현재)
- ✅ 설정 완료
- ✅ 테스트 통과
- ✅ 수동 영상 제작
- 목표: 주 1-2개 영상, 포맷 테스트

### Phase 2: 안정화 (2주 후)
- 자동 업로드 활성화
- ElevenLabs TTS 업그레이드
- 성과 분석 기반 최적화
- 목표: 주 3-4개 영상, 품질 향상

### Phase 3: 확장 (1개월 후)
- 다중 포맷 자동 선택
- 고급 모니터링
- 다른 플랫폼 확장
- 목표: 주 5-7개 영상, 수익화

## 💡 유용한 명령어들

### 개발/디버그
```bash
# 상세 로그와 함께 실행
python main.py --mode test --debug

# 특정 포맷만 테스트
python main.py --mode generate --format format_a

# 업로드 없이 전체 파이프라인 테스트
python main.py --mode full --dry-run

# 설정 검증만
python -c "import yaml; print(yaml.safe_load(open('config/config.yaml')))"
```

### 모니터링
```bash
# 로그 실시간 확인
tail -f logs/main.log

# 임시 파일 정리
rm -rf temp/*

# 생성된 영상 확인
ls -la output/
```

## 📚 추가 학습 자료

### 프로젝트 문서
- [API 문서](docs/API.md) - 각 모듈의 상세 API
- [설정 가이드](docs/CONFIGURATION.md) - 고급 설정 옵션
- [문제해결](docs/TROUBLESHOOTING.md) - 상세 문제해결 가이드

### 외부 자료
- [Claude API 문서](https://docs.anthropic.com/claude/docs)
- [YouTube Data API](https://developers.google.com/youtube/v3)
- [MoviePy 문서](https://moviepy.readthedocs.io/)

## 🎯 다음 단계

설정이 완료되었다면:

1. **첫 주**: 매일 `format_b` (교육형)로 1개씩 제작하여 프로세스 익히기
2. **둘째 주**: `format_a`, `format_c` 테스트하며 최적 포맷 찾기  
3. **셋째 주**: 자동 업로드 활성화 및 성과 분석
4. **넷째 주**: 월간 리포트 작성 및 개선 계획 수립

**성공을 위한 핵심**: 완벽함보다는 일관성. 매일 조금씩이라도 진행하며 데이터를 쌓아가는 것이 중요합니다!

---

**문제가 있거나 추가 도움이 필요하시면 GitHub Issues에 등록해주세요.**