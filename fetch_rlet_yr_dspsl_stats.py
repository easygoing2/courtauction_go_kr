"""
대법원 법원경매정보 - 부동산 연도별 매각통계 조회

API: POST /pgj/pgj161/selectRletYrDspslStats.on
설명: 시작년도~종료년도 범위의 각 연도별 법원 통계를 조회하여 JSON 파일로 저장합니다.

사용 예시:
    python fetch_rlet_yr_dspsl_stats.py --start 2020 --end 2026
    python fetch_rlet_yr_dspsl_stats.py   (실행 후 연도 직접 입력)
"""

import argparse
import json
import time
from pathlib import Path

import requests

# ──────────────────────────────────────────────
# 1. 기본 설정
# ──────────────────────────────────────────────

# API 주소
API_URL = "https://www.courtauction.go.kr/pgj/pgj161/selectRletYrDspslStats.on"

# 통계 화면 주소 (세션 확보 및 Referer 헤더에 사용)
PAGE_URL = (
    "https://www.courtauction.go.kr/pgj/index.on"
    "?w2xPath=/pgj/ui/pgj100/PGJ161M01.xml"
)

# JSON 파일 저장 폴더
OUTPUT_DIR = Path(__file__).parent / "data"

# 연도별 API 호출 사이 대기 시간(초) - 서버에 부담을 주지 않기 위함
REQUEST_DELAY = 0.5


def create_session() -> requests.Session:
    """
    requests.Session 객체를 만들고 공통 헤더를 설정합니다.

    Session을 사용하면 쿠키(JSESSIONID 등)가 자동으로 유지되어
    로그인 없이도 API를 호출할 수 있습니다.
    """
    session = requests.Session()
    session.headers.update(
        {
            # 브라우저처럼 보이도록 User-Agent 설정 (봇 차단 회피)
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/150.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        }
    )
    return session


def init_session(session: requests.Session) -> None:
    """
    통계 페이지에 먼저 접속하여 세션 쿠키(JSESSIONID)를 발급받습니다.

    이 사이트는 쿠키 없이 API를 바로 호출하면 오류가 발생하므로
    반드시 페이지 접속 → API 호출 순서를 지켜야 합니다.
    """
    response = session.get(PAGE_URL, timeout=30)
    response.raise_for_status()  # HTTP 4xx/5xx 이면 예외 발생


def fetch_stats(session: requests.Session, year: str) -> dict:
    """
    부동산 연도별 매각통계 API를 호출하고 JSON 응답을 반환합니다.

    Args:
        session: 쿠키가 설정된 requests.Session
        year:    조회 연도 (예: "2026")

    Returns:
        API 응답 전체를 dict 형태로 반환
    """
    # 요청 본문 (브라우저 개발자 도구에서 확인한 형식과 동일)
    payload = {"dma_year": {"year": year}}

    # API 전용 헤더 (법원경매 사이트 WebSquare 프레임워크 규격)
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json;charset=UTF-8",
        "Origin": "https://www.courtauction.go.kr",
        "Referer": PAGE_URL,
        "SC-Pgmid": "PGJ161M01",        # 화면 ID
        "SC-Userid": "SYSTEM",           # 비로그인 사용자
        "submissionid": "mf_sbm_stats",  # 폼 제출 ID
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }

    response = session.post(API_URL, headers=headers, json=payload, timeout=30)
    response.raise_for_status()

    data = response.json()

    # API 자체 오류 응답 처리 (HTTP 200이지만 errors 필드에 메시지가 있는 경우)
    if data.get("errors"):
        error_msg = data["errors"].get("errorMessage", "알 수 없는 오류")
        raise RuntimeError(f"API 오류: {error_msg}")

    return data


def save_json(data: dict, filepath: Path) -> None:
    """
    dict 데이터를 UTF-8 JSON 파일로 저장합니다.

    ensure_ascii=False → 한글을 \\uXXXX 형태로 변환하지 않음
    indent=2           → 사람이 읽기 쉽게 2칸 들여쓰기
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_output_path(year: int) -> Path:
    """연도별 저장 파일 경로를 반환합니다. (예: data/rlet_yr_dspsl_stats_2026.json)"""
    return OUTPUT_DIR / f"rlet_yr_dspsl_stats_{year}.json"


def parse_year(value: str, label: str) -> int:
    """
    연도 문자열을 정수로 변환하고 유효성을 검사합니다.

    Args:
        value: 사용자가 입력한 연도 (예: "2020")
        label: 오류 메시지에 표시할 이름 (예: "시작년도")
    """
    try:
        year = int(value)
    except ValueError:
        raise ValueError(f"{label}는 숫자(연도)로 입력해 주세요. 입력값: {value}")

    if year < 2000 or year > 2100:
        raise ValueError(f"{label}는 2000~2100 사이여야 합니다. 입력값: {year}")

    return year


def get_year_range(start: int | None, end: int | None) -> tuple[int, int]:
    """
    시작년도와 종료년도를 받아 유효한 범위를 반환합니다.

    명령줄 인자가 없으면 input()으로 직접 입력받습니다.
    """
    if start is None:
        start = parse_year(input("시작년도를 입력하세요 (예: 2020): ").strip(), "시작년도")
    if end is None:
        end = parse_year(input("종료년도를 입력하세요 (예: 2026): ").strip(), "종료년도")

    if start > end:
        raise ValueError(f"시작년도({start})가 종료년도({end})보다 클 수 없습니다.")

    return start, end


def fetch_and_save_range(start_year: int, end_year: int) -> list[Path]:
    """
    시작년도부터 종료년도까지 각 연도의 통계를 조회하고 파일로 저장합니다.

    Returns:
        저장된 파일 경로 목록
    """
    total_years = end_year - start_year + 1
    saved_files: list[Path] = []

    print(f"[1/2] 세션 초기화 중...")
    session = create_session()
    init_session(session)

    print(f"[2/2] {start_year}~{end_year}년 통계 조회 및 저장 ({total_years}개 연도)")
    print("-" * 50)

    for index, year in enumerate(range(start_year, end_year + 1), start=1):
        year_str = str(year)
        print(f"  ({index}/{total_years}) {year}년 조회 중...", end=" ")

        result = fetch_stats(session, year_str)

        stats_list = result.get("data", {}).get("dlt_statsList", [])
        output_path = get_output_path(year)
        save_json(result, output_path)

        saved_files.append(output_path)
        print(f"→ {len(stats_list)}개 법원, 저장: {output_path.name}")

        # 마지막 연도가 아니면 잠시 대기
        if index < total_years:
            time.sleep(REQUEST_DELAY)

    return saved_files


def build_arg_parser() -> argparse.ArgumentParser:
    """명령줄 인자 파서를 생성합니다."""
    parser = argparse.ArgumentParser(
        description="법원경매 부동산 연도별 매각통계를 조회하여 JSON 파일로 저장합니다."
    )
    parser.add_argument(
        "--start", "-s",
        type=str,
        help="조회 시작년도 (예: 2020). 생략 시 실행 후 직접 입력",
    )
    parser.add_argument(
        "--end", "-e",
        type=str,
        help="조회 종료년도 (예: 2026). 생략 시 실행 후 직접 입력",
    )
    return parser


def main() -> None:
    """전체 실행 흐름: 연도 입력 → 범위 조회 → 연도별 JSON 저장"""
    parser = build_arg_parser()
    args = parser.parse_args()

    # 명령줄 인자가 있으면 변환, 없으면 None → input()으로 입력받음
    start = parse_year(args.start, "시작년도") if args.start else None
    end = parse_year(args.end, "종료년도") if args.end else None

    start_year, end_year = get_year_range(start, end)

    saved_files = fetch_and_save_range(start_year, end_year)

    print("-" * 50)
    print(f"완료! 총 {len(saved_files)}개 파일 저장:")
    for path in saved_files:
        print(f"  - {path}")


if __name__ == "__main__":
    main()
