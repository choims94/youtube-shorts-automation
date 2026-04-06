"""
한국어 폰트 관리자

matplotlib 차트에서 한국어 깨짐(tufu) 현상을 방지하고,
macOS 기본 한글 폰트를 자동 감지하여 설정합니다.

Author: 최팀장
Created: 2026-04-06
"""

import os
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class KoreanFontManager:
    """한국어 폰트 자동 감지 및 설정 관리자"""
    
    # macOS 한글 폰트 우선순위 목록
    MACOS_FONTS = [
        "Apple SD Gothic Neo",       # macOS 기본 (가장 우선)
        "NanumGothicEdu",           # 나눔고딕 교육용
        "NanumGothic",              # 나눔고딕
        "AppleGothicaNeo",          # 애플 고딕
        "MalgunGothic",             # 맑은 고딕
    ]
    
    # Linux 한글 폰트 대체 목록
    LINUX_FONTS = [
        "NanumGothic",
        "Noto Sans KR",
        "D2Coding",
    ]
    
    def __init__(self):
        self._detected_font: Optional[str] = None
        self._is_setup = False
    
    @property
    def detected_font(self) -> Optional[str]:
        """감지된 폰트 이름 반환"""
        if self._detected_font is None:
            self._detect_font()
        return self._detected_font
    
    def _detect_font(self) -> None:
        """시스템에서 사용 가능한 한글 폰트 감지"""
        try:
            import matplotlib.font_manager as fm
        except ImportError:
            # matplotlib 없으면 기본 폰트 사용
            self._detected_font = "Apple SD Gothic Neo"
            return
        
        # 시스템 폰트 목록 가져오기
        font_list = fm.findSystemFonts()
        available_fonts = set()
        
        for font_path in font_list:
            try:
                font_prop = fm.FontProperties(fname=font_path)
                font_name = font_prop.get_name()
                available_fonts.add(font_name)
            except Exception:
                continue
        
        # 우선순위에 따라 감지
        if "darwin" in os.sys.platform:
            candidates = self.MACOS_FONTS
        else:
            candidates = self.LINUX_FONTS
        
        for font_name in candidates:
            if font_name in available_fonts:
                self._detected_font = font_name
                logger.info(f"한국어 폰트 감지: {font_name}")
                return
        
        # 감지 실패 시 기본값
        self._detected_font = "Apple SD Gothic Neo"
        logger.warning(f"한국어 폰트 감지 실패, 기본값 사용: {self._detected_font}")
    
    def setup_matplotlib_korean(self) -> str:
        """
        matplotlib 한국어 설정 적용
        
        Returns:
            적용된 폰트 이름
        """
        if self._is_setup:
            return self._detected_font or ""
        
        font_family = self.detected_font or "Apple SD Gothic Neo"
        
        import matplotlib.pyplot as plt
        import matplotlib
        
        matplotlib.rcParams.update({
            'font.family': font_family,
            'axes.unicode_minus': False,  # 마이너스 기호 깨짐 방지
        })
        
        plt.rc('font', family=font_family)
        
        self._is_setup = True
        logger.info(f"matplotlib 한국어 설정 완료: {font_family}")
        return font_family
    
    def get_fallback_chain(self) -> list[str]:
        """폰트 폴백 체인 반환"""
        if "darwin" in os.sys.platform:
            return self.MACOS_FONTS
        return self.LINUX_FONTS
    
    def has_korean_font(self) -> bool:
        """한국어 폰트 사용 가능 여부 확인"""
        font = self.detected_font
        return font is not None and font in self.get_fallback_chain()


# 모듈 수준 간편 함수
_font_manager: Optional[KoreanFontManager] = None

def setup_korean_font() -> str:
    """간편 한국어 폰트 설정"""
    global _font_manager
    if _font_manager is None:
        _font_manager = KoreanFontManager()
    return _font_manager.setup_matplotlib_korean()

def get_korean_font_path() -> Optional[str]:
    """
    시스템에서 사용 가능한 한국어 폰트 파일 경로 반환.
    MoviePy TextClip 등에서 직접 파일 경로를 요구할 때 사용.
    """
    global _font_manager
    if _font_manager is None:
        _font_manager = KoreanFontManager()
    
    font_name = _font_manager.detected_font
    if not font_name:
        return None
    
    # macOS에서 폰트 파일 경로 찾기
    import os
    font_search_paths = [
        f"/System/Library/Fonts/{font_name}.ttc",
        f"/System/Library/Fonts/{font_name}.ttf",
        f"/Library/Fonts/{font_name}.ttc",
        f"/Library/Fonts/{font_name}.ttf",
        f"/System/Library/AssetsV2/com_apple_MobileAsset_Font6/{font_name}.ttc",
    ]
    
    # Apple SD Gothic Neo의 실제 경로 (macOS 기본)
    macos_font_aliases = {
        "Apple SD Gothic Neo": "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        "AppleGothic": "/System/Library/Fonts/AppleGothic.ttf",
        "MalgunGothic": "/Library/Fonts/MalgunGothic.ttf",  # Windows 폰트, macOS에 없을 수 있음
    }
    
    if font_name in macos_font_aliases:
        path = macos_font_aliases[font_name]
        if os.path.exists(path):
            return path
    
    # 일반 경로 검색
    for path in font_search_paths:
        if os.path.exists(path):
            return path
    
    # matplotlib에서 폰트 파일 경로 찾기 시도
    try:
        import matplotlib.font_manager as fm
        for font_path in fm.findSystemFonts():
            try:
                prop = fm.FontProperties(fname=font_path)
                if prop.get_name() == font_name:
                    return font_path
            except Exception:
                continue
    except ImportError:
        pass
    
    return None
