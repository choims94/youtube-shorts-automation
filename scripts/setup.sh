#!/bin/bash

# 유튜브 쇼츠 자동화 프로젝트 설정 스크립트
# Author: 최팀장
# Created: 2026-04-06

echo "🎬 유튜브 쇼츠 자동화 프로젝트 설정을 시작합니다..."
echo "=================================================="

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 오류 발생시 스크립트 중단
set -e

# 현재 디렉토리 확인
if [[ ! -f "main.py" ]]; then
    echo -e "${RED}❌ 프로젝트 루트 디렉토리에서 실행해주세요.${NC}"
    exit 1
fi

echo -e "${BLUE}📋 1. 시스템 요구사항 확인...${NC}"

# Python 버전 확인
python_version=$(python3 --version 2>/dev/null | cut -d' ' -f2 | cut -d'.' -f1,2 || echo "0.0")
required_version="3.11"

if [[ $(echo "$python_version >= $required_version" | bc 2>/dev/null || echo "0") -eq 1 ]]; then
    echo -e "  ✅ Python $python_version (요구: $required_version+)"
else
    echo -e "  ${RED}❌ Python $required_version 이상이 필요합니다. 현재: $python_version${NC}"
    exit 1
fi

# FFmpeg 확인
if command -v ffmpeg &> /dev/null; then
    ffmpeg_version=$(ffmpeg -version 2>/dev/null | head -n 1 | cut -d' ' -f3)
    echo -e "  ✅ FFmpeg $ffmpeg_version"
else
    echo -e "  ${YELLOW}⚠️  FFmpeg가 설치되지 않았습니다.${NC}"
    echo -e "     macOS: brew install ffmpeg"
    echo -e "     Ubuntu: sudo apt-get install ffmpeg"
    read -p "계속하시겠습니까? (y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo -e "${BLUE}🐍 2. Python 가상환경 설정...${NC}"

# 기존 venv 확인
if [[ -d "venv" ]]; then
    echo -e "  ${YELLOW}⚠️  기존 venv 디렉토리가 있습니다.${NC}"
    read -p "삭제하고 새로 만드시겠습니까? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf venv
        echo -e "  🗑️  기존 venv 삭제됨"
    fi
fi

# 가상환경 생성 (없을 경우에만)
if [[ ! -d "venv" ]]; then
    echo -e "  🔨 가상환경 생성 중..."
    python3 -m venv venv
    echo -e "  ✅ 가상환경 생성 완료"
fi

# 가상환경 활성화
echo -e "  🚀 가상환경 활성화 중..."
source venv/bin/activate

# pip 업그레이드
echo -e "  📦 pip 업그레이드 중..."
pip install --upgrade pip > /dev/null 2>&1

echo -e "${BLUE}📦 3. 패키지 설치...${NC}"

# requirements.txt 존재 확인
if [[ ! -f "requirements.txt" ]]; then
    echo -e "  ${RED}❌ requirements.txt 파일이 없습니다.${NC}"
    exit 1
fi

# 패키지 설치
echo -e "  📥 필수 패키지 설치 중... (시간이 소요될 수 있습니다)"
pip install -r requirements.txt

echo -e "  ✅ 패키지 설치 완료"

echo -e "${BLUE}🔐 4. 환경변수 설정...${NC}"

# .env 파일 생성 (없을 경우)
if [[ ! -f ".env" ]]; then
    if [[ -f ".env.example" ]]; then
        cp .env.example .env
        echo -e "  📄 .env 파일 생성됨 (.env.example에서 복사)"
    else
        echo -e "  ${RED}❌ .env.example 파일이 없습니다.${NC}"
        exit 1
    fi
else
    echo -e "  ✅ .env 파일이 이미 존재합니다."
fi

# API 키 설정 확인
echo -e "  🔑 API 키 설정을 확인해주세요:"

# 필수 API 키들
required_keys=("ANTHROPIC_API_KEY" "YOUTUBE_API_KEY" "YOUTUBE_CLIENT_ID" "YOUTUBE_CLIENT_SECRET")

for key in "${required_keys[@]}"; do
    if grep -q "^$key=your_" .env 2>/dev/null; then
        echo -e "  ${YELLOW}⚠️  $key 설정 필요${NC}"
    elif grep -q "^$key=" .env 2>/dev/null; then
        echo -e "  ✅ $key 설정됨"
    else
        echo -e "  ${YELLOW}⚠️  $key 누락${NC}"
    fi
done

echo -e "${BLUE}📁 5. 디렉토리 구조 확인...${NC}"

# 필요한 디렉토리들 생성
directories=("logs" "temp" "output" "temp/audio")

for dir in "${directories[@]}"; do
    if [[ ! -d "$dir" ]]; then
        mkdir -p "$dir"
        echo -e "  📁 $dir 디렉토리 생성"
    else
        echo -e "  ✅ $dir 디렉토리 존재"
    fi
done

echo -e "${BLUE}🧪 6. 시스템 테스트...${NC}"

echo -e "  🔬 기본 모듈 import 테스트..."

# Python 모듈 import 테스트
python3 -c "
import sys
sys.path.append('.')

try:
    from data_collection.trading_bot_api import TradingBotAPI
    from content_generation.claude_client import ClaudeClient
    from quality_control.human_review_checklist import HumanReviewChecklist
    print('✅ 모든 모듈 import 성공')
except ImportError as e:
    print(f'❌ 모듈 import 실패: {e}')
    sys.exit(1)
" 2>/dev/null

if [[ $? -eq 0 ]]; then
    echo -e "  ✅ 모듈 import 테스트 통과"
else
    echo -e "  ${RED}❌ 모듈 import 테스트 실패${NC}"
    echo -e "  🔍 문제 해결: pip install -r requirements.txt 재실행"
fi

echo -e "${GREEN}🎉 설정 완료!${NC}"
echo "=================================================="

echo -e "${BLUE}📝 다음 단계:${NC}"
echo ""
echo "1. API 키 설정:"
echo "   nano .env"
echo ""
echo "2. 시스템 테스트:"
echo "   source venv/bin/activate"
echo "   python main.py --mode test"
echo ""
echo "3. 첫 대본 생성:"
echo "   python main.py --mode generate --format format_b"
echo ""
echo "4. 빠른 시작 가이드:"
echo "   cat docs/QUICKSTART.md"
echo ""

# API 키가 설정되지 않은 경우 경고
if grep -q "your_.*_here" .env 2>/dev/null; then
    echo -e "${YELLOW}⚠️  경고: .env 파일에서 API 키들을 실제 값으로 변경해주세요!${NC}"
    echo ""
fi

echo -e "${GREEN}✨ 유튜브 쇼츠 자동화 프로젝트 설정이 완료되었습니다!${NC}"