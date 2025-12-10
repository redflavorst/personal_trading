# 트레이딩 저널 앱 개발 로드맵

## 프로젝트 비전

**목표:** 매매 기회 발굴 → 실제 매매 → 저널 기록 → 복기 → 개선의 완전한 트레이딩 사이클을 지원하는 개인 트레이딩 시스템

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Watch List │ -> │   매매 실행  │ -> │  저널 기록   │ -> │  분석/복기   │
│  (기회 발굴) │    │  (체결 내역) │    │ (전략/감정)  │    │  (패턴 발견) │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
       ^                                                        │
       └────────────────────── 개선 ─────────────────────────────┘
```

---

## 현재 상태

### 완료된 항목
- [x] 프로젝트 기본 구조 (Clean Architecture)
- [x] 키움 API 연동 (로그인, 인증)
- [x] SQLite 데이터베이스 설정
- [x] 종목 정보 관리 (코스피/코스닥 전 종목)
- [x] 일봉 데이터 조회 기능

### 현재 폴더 구조
```
d:\finance\kiwoom\
├── src/
│   ├── api/
│   │   ├── auth.py              # 로그인 및 인증
│   │   └── get_daily.py         # 일봉 차트 데이터 조회
│   ├── database/
│   │   └── db_manager.py        # SQLite DB 관리
│   ├── ui/                      # 사용자 인터페이스 (미구현)
│   ├── logic/                   # 비즈니스 로직 (미구현)
│   └── main.py                  # 메인 실행 파일
├── data/
│   └── trades.db                # SQLite 데이터베이스
├── scripts/
│   ├── update_stock_info.py     # 종목 정보 업데이트
│   └── export_daily_to_excel.py # 엑셀 내보내기
└── CLAUDE.md                    # 개발 가이드라인
```

---

## Phase 1: 핵심 저널 기능 (MVP)

> 목표: 매매 기록을 자동으로 수집하고, 기본적인 저널 작성이 가능한 상태

### 1.1 매매 체결 내역 자동 수집
**우선순위: 🔴 높음**

- [ ] 키움 API 체결 내역 조회 기능 구현 (`src/api/trade_history.py`)
- [ ] 체결 내역 DB 테이블 설계 및 생성
- [ ] 일별 체결 내역 자동 동기화 스크립트

```sql
-- 예상 테이블 구조
CREATE TABLE trades (
    id INTEGER PRIMARY KEY,
    stock_code TEXT NOT NULL,
    stock_name TEXT,
    trade_type TEXT,           -- 'BUY' / 'SELL'
    quantity INTEGER,
    price REAL,
    total_amount REAL,
    fee REAL,
    tax REAL,
    net_amount REAL,
    traded_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 1.2 트레이드 태깅 시스템
**우선순위: 🟡 중간**

- [ ] 전략 태그 테이블 생성 (돌파매매, 눌림목, 실적발표, 스윙, 단타 등)
- [ ] 감정 태그 테이블 생성 (확신, 불안, FOMO, 계획대로 등)
- [ ] 매매-태그 연결 테이블 (다대다 관계)

```sql
CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT,             -- 'strategy' / 'emotion' / 'custom'
    color TEXT                 -- UI 표시용 색상
);

CREATE TABLE trade_tags (
    trade_id INTEGER,
    tag_id INTEGER,
    PRIMARY KEY (trade_id, tag_id)
);
```

### 1.3 트레이딩 저널 기본 기능
**우선순위: 🔴 높음**

- [ ] 저널 엔트리 테이블 설계
- [ ] 매매별 메모/전략/복기 기록 기능
- [ ] 매매 진입/청산 이유 기록

```sql
CREATE TABLE journal_entries (
    id INTEGER PRIMARY KEY,
    trade_id INTEGER,
    entry_reason TEXT,         -- 진입 이유
    exit_reason TEXT,          -- 청산 이유
    strategy_note TEXT,        -- 전략 메모
    emotion_note TEXT,         -- 감정 상태
    lesson_learned TEXT,       -- 배운 점
    rating INTEGER,            -- 매매 평가 (1-5)
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    FOREIGN KEY (trade_id) REFERENCES trades(id)
);
```

### 1.4 수익률 자동 계산
**우선순위: 🟡 중간**

- [ ] 종목별 평균 매수가 계산
- [ ] 실현 손익 계산 (수수료, 세금 포함)
- [ ] 포지션 상태 추적 (보유중/청산완료)

---

## Phase 2: 전략별 Watch List

> 목표: 일봉 데이터를 기반으로 매매 기회를 자동 스캐닝

### 2.1 전략 프레임워크 구축
**우선순위: 🔴 높음**

- [ ] 전략 베이스 클래스 설계 (`src/logic/strategies/base_strategy.py`)
- [ ] 전략 인터페이스 정의

```python
# src/logic/strategies/base_strategy.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List

@dataclass
class ScanResult:
    stock_code: str
    stock_name: str
    trigger_price: float
    signal_strength: float  # 0.0 ~ 1.0
    reason: str

class BaseStrategy(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        pass
    
    @abstractmethod
    def scan(self, daily_data: pd.DataFrame) -> bool:
        """단일 종목 데이터로 조건 충족 여부 판단"""
        pass
    
    @abstractmethod
    def get_scan_result(self, daily_data: pd.DataFrame) -> ScanResult:
        """스캔 결과 상세 정보 반환"""
        pass
```

### 2.2 기본 전략 구현
**우선순위: 🟡 중간**

구현할 전략 목록:

| 전략명 | 파일명 | 설명 |
|--------|--------|------|
| 이동평균선 돌파 | `ma_breakout.py` | 20일선 돌파 임박 종목 |
| 골든크로스 | `golden_cross.py` | 5MA가 20MA 상향 돌파 |
| 박스권 돌파 | `box_breakout.py` | N일 신고가 갱신 |
| 거래량 급증 | `volume_surge.py` | 평균 거래량 대비 200%+ |
| 눌림목 | `pullback.py` | 상승 추세 중 단기 조정 |
| 52주 신고가 | `yearly_high.py` | 52주 최고가 근접 |

```
src/logic/strategies/
├── __init__.py
├── base_strategy.py
├── ma_breakout.py
├── golden_cross.py
├── box_breakout.py
├── volume_surge.py
├── pullback.py
└── yearly_high.py
```

### 2.3 종목 스캐너
**우선순위: 🔴 높음**

- [ ] 전 종목 일괄 스캐닝 기능 (`src/logic/scanner.py`)
- [ ] 스캔 결과 DB 저장
- [ ] 스캔 스케줄링 (장 마감 후 자동 실행)

### 2.4 Watch List 관리
**우선순위: 🟡 중간**

- [ ] Watch List 테이블 설계
- [ ] 종목 상태 관리 (watching → entered → passed)
- [ ] 알림 설정 (가격 도달 시)

```sql
CREATE TABLE strategies (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    module_name TEXT,          -- Python 모듈명
    parameters_json TEXT,      -- 전략 파라미터 (JSON)
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP
);

CREATE TABLE watchlist (
    id INTEGER PRIMARY KEY,
    strategy_id INTEGER,
    stock_code TEXT NOT NULL,
    stock_name TEXT,
    detected_date DATE,
    trigger_price REAL,
    current_price REAL,
    signal_strength REAL,
    status TEXT DEFAULT 'watching',  -- watching/entered/passed/expired
    notes TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    FOREIGN KEY (strategy_id) REFERENCES strategies(id)
);
```

---

## Phase 3: 인터랙티브 차트 (TradingView 스타일)

> 목표: 웹 기반 인터랙티브 차트로 매매 복기 경험 향상

### 3.1 백엔드 API 구축
**우선순위: 🔴 높음**

- [ ] FastAPI 프로젝트 설정 (`src/api/server.py`)
- [ ] REST API 엔드포인트 설계

```
GET  /api/stocks                    # 종목 목록
GET  /api/stocks/{code}/daily       # 일봉 데이터
GET  /api/stocks/{code}/trades      # 해당 종목 매매 내역
GET  /api/watchlist                 # Watch List
GET  /api/watchlist/{strategy_id}   # 전략별 Watch List
POST /api/journal                   # 저널 작성
GET  /api/journal/{trade_id}        # 저널 조회
```

### 3.2 프론트엔드 차트 구현
**우선순위: 🔴 높음**

기술 스택: **Lightweight Charts** (TradingView 오픈소스)

- [ ] 기본 캔들스틱 차트
- [ ] 거래량 하단 패널
- [ ] 이동평균선 오버레이 (5, 20, 60, 120일)
- [ ] 줌/패닝 기능
- [ ] 크로스헤어 + 가격 표시

### 3.3 매매 시점 시각화
**우선순위: 🟡 중간**

- [ ] 매수/매도 마커 표시 (화살표 + 가격)
- [ ] 마커 클릭 시 저널 팝업
- [ ] 손익 구간 색상 표시

### 3.4 드로잉 도구 (선택)
**우선순위: 🟢 낮음**

- [ ] 추세선 그리기
- [ ] 지지/저항선
- [ ] 드로잉 데이터 저장

---

## Phase 4: 분석 & 인사이트

> 목표: 매매 패턴을 발견하고 개선점을 도출

### 4.1 기본 통계 대시보드
**우선순위: 🟡 중간**

- [ ] 총 수익률, 승률 계산
- [ ] 평균 수익/손실 비율
- [ ] 최대 연속 손실/이익

### 4.2 패턴 분석
**우선순위: 🟡 중간**

- [ ] 요일별 승률 분석
- [ ] 시간대별 성과 (장 초반/중반/후반)
- [ ] 태그별 수익률 비교
- [ ] 보유 기간과 수익률 상관관계

### 4.3 리포트 자동 생성
**우선순위: 🟢 낮음**

- [ ] 주간 리포트
- [ ] 월간 리포트
- [ ] PDF/마크다운 내보내기

---

## Phase 5: 규칙 & 알림

> 목표: 일관된 매매 습관 형성 지원

### 5.1 매매 규칙 체크리스트
**우선순위: 🟢 낮음**

- [ ] 개인 매매 규칙 등록
- [ ] 매매 전 체크리스트 UI
- [ ] 규칙 준수율 추적

### 5.2 알림 시스템
**우선순위: 🟢 낮음**

- [ ] Slack 웹훅 연동
- [ ] Watch List 가격 도달 알림
- [ ] 장 마감 후 저널 작성 리마인더
- [ ] 주간 리뷰 알림

---

## 기술 스택 요약

| 영역 | 기술 |
|------|------|
| 언어 | Python 3.10+ |
| 증권 API | 키움 Open API |
| 데이터베이스 | SQLite |
| 백엔드 | FastAPI |
| 프론트엔드 | HTML/CSS/JS + Lightweight Charts |
| 알림 | Slack Webhook |
| 테스트 | pytest |

---

## 확장 폴더 구조 (최종)

```
d:\finance\kiwoom\
├── src/
│   ├── api/
│   │   ├── auth.py
│   │   ├── get_daily.py
│   │   ├── trade_history.py      # [NEW] 체결 내역 조회
│   │   └── server.py             # [NEW] FastAPI 서버
│   ├── database/
│   │   ├── db_manager.py
│   │   ├── models.py             # [NEW] 데이터 모델
│   │   └── repositories/         # [NEW] Repository 패턴
│   │       ├── trade_repository.py
│   │       ├── journal_repository.py
│   │       └── watchlist_repository.py
│   ├── logic/
│   │   ├── strategies/           # [NEW] 전략 모듈
│   │   │   ├── base_strategy.py
│   │   │   ├── ma_breakout.py
│   │   │   └── ...
│   │   ├── scanner.py            # [NEW] 종목 스캐너
│   │   └── analyzer.py           # [NEW] 분석 로직
│   ├── ui/
│   │   ├── static/               # [NEW] 정적 파일
│   │   │   ├── css/
│   │   │   └── js/
│   │   │       └── chart.js      # Lightweight Charts
│   │   └── templates/            # [NEW] HTML 템플릿
│   │       ├── index.html
│   │       ├── chart.html
│   │       └── journal.html
│   └── main.py
├── data/
│   └── trades.db
├── scripts/
│   ├── update_stock_info.py
│   ├── sync_trades.py            # [NEW] 체결 내역 동기화
│   ├── daily_scan.py             # [NEW] 일일 스캔
│   └── export_daily_to_excel.py
├── tests/                        # [NEW] 테스트
│   ├── test_strategies/
│   ├── test_repositories/
│   └── test_analyzer/
├── CLAUDE.md
└── ROADMAP.md                    # 이 파일
```

---

## 마일스톤 일정 (예상)

| 마일스톤 | 주요 기능 | 예상 기간 |
|----------|-----------|-----------|
| M1 | 매매 체결 자동 수집 + 기본 저널 | 2주 |
| M2 | Watch List + 2개 전략 | 2주 |
| M3 | 인터랙티브 차트 MVP | 2주 |
| M4 | 분석 대시보드 | 1주 |
| M5 | 알림 + 규칙 체크리스트 | 1주 |

---

## 다음 액션 아이템

1. **[즉시]** 현재 DB 스키마 확인 및 문서화
2. **[이번 주]** Phase 1.1 매매 체결 내역 조회 API 구현
3. **[이번 주]** trades 테이블 생성 및 테스트 데이터 삽입

---

*마지막 업데이트: 2025-01*
