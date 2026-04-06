# 유튜브 쇼츠 자동화 프로젝트

## 📋 프로젝트 개요
자동매매봇 데이터를 기반으로 한 YouTube Shorts 반자동 제작 시스템

### 🎯 핵심 목표
- **월 $1 비용으로 시작** (MVP)
- **실제 거래 데이터 기반** 독점 콘텐츠
- **법적 안전성 보장** (교육/개발 과정 공유)
- **체계적 품질 관리** (7항목 체크리스트)

## 🏗️ 시스템 아키텍처

```
📊 자동매매봇 데이터 → 🤖 Claude AI → 🎬 영상 제작 → 👨‍💻 인간 검수 → 📺 YouTube
```

## 📦 모듈 구조

```
유튜브쇼츠자동화/
├── data_collection/      # 데이터 수집 (자동매매봇 + 시장)
├── content_generation/   # AI 콘텐츠 생성 (Claude API)
├── video_production/     # 영상 제작 (MoviePy)
├── quality_control/      # 품질/법적 검증
├── upload_automation/    # YouTube API 업로드
├── monitoring/           # 성과 모니터링
├── tests/               # 테스트
├── docs/                # 문서
├── config/              # 설정 파일
├── logs/                # 로그
└── temp/                # 임시 파일
```

## 🚀 Quick Start

### 1. 환경 설정
```bash
cd 유튜브쇼츠자동화
python -m venv venv
source venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
```

### 2. 환경변수 설정
```bash
cp .env.example .env
# .env 파일에 API 키 설정
```

### 3. 설정 파일 수정
```bash
# config/config.yaml 파일 수정
```

### 4. 첫 영상 생성 테스트
```bash
python main.py --mode test
```

## 🎨 A/B/C 콘텐츠 포맷

- **포맷A: 실적공개형** - 직관적 수익률 공개
- **포맷B: 교육/기술공유형** - 알고리즘 설명
- **포맷C: 실패분석형** - 버그/오류 분석

## ✅ 7항목 품질 체크리스트

### 자동 검증 (4개)
- [x] 영상 길이 (30-90초)
- [x] 해상도 (1080x1920)
- [x] 면책 고지 포함
- [x] 투자 권유 표현 금지

### 인간 검수 (3개)
- [ ] 음성-영상 싱크
- [ ] 교육적 가치 포함
- [ ] 적절한 제목 수준

## 💰 단계별 비용

| Phase | 월 비용 | 주요 특징 |
|-------|--------|----------|
| MVP | $1 | Edge-TTS + 무료음원 |
| 안정화 | $31 | ElevenLabs + 유료음원 |
| 성장 | $150 | 고품질 + 마케팅 |

## 📈 수익화 목표

- **수익화 조건**: 구독자 1,000명 + 90일 내 쇼츠 1,000만 조회
- **보수적 시나리오**: 30개월 달성
- **투자 회수**: 42개월

## ⚖️ 법적 안전 가이드

1. **절대 금지 표현**
   - "무조건 수익", "100% 성공"
   - "투자 추천", "매수/매도 시점"
   
2. **필수 포함 표현**
   - "투자 조언이 아닌 개발 경험 공유"
   - "개인의 실험적 프로젝트"

## 🔧 기술 스택

- **AI**: Claude 3.5 Sonnet + Haiku
- **TTS**: Edge-TTS → ElevenLabs
- **영상**: MoviePy + FFmpeg
- **음원**: Pixabay → Epidemic Sound
- **배포**: YouTube Data API v3

## 📊 성과 추적

- 조회수, 시청시간, 구독자 증가
- API 비용 실시간 모니터링
- A/B/C 포맷별 성과 비교

---

**Created**: 2026-04-06
**Author**: 최팀장
**Version**: 1.0.0