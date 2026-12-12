# -*- coding: utf-8 -*-
"""기록 CSV 를 읽어 분류별로 묶어 보는 프로그램.

실행
    python3 main.py
    python3 main.py --search

주의
    이 코드는 어딘가 고장나 있습니다. 어디가 왜 고장났는지 찾는 것이
    13주차의 첫 번째 일입니다. 고치기 전에 「명세」부터 복원하세요.
"""
import argparse
import csv

import config


def 읽기(경로):
    """CSV 파일을 읽어 사전 목록으로 돌려준다."""
    try:
        with open(경로, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except:
        return []


def 찾기(행들, 검색어):
    """검색어가 포함된 CSV 행을 모든 열에서 찾아 돌려준다."""
    검색어 = 검색어.strip().casefold()
    if not 검색어:
        return []

    return [
        행 for 행 in 행들
        if any(
            검색어 in 값.casefold()
            for 값 in 행.values()
            if 값 is not None
        )
    ]


def 검색결과_요약(행들, 설정):
    """검색된 행을 화면에 표시할 요약 문자열로 만든다."""
    if not 행들:
        return "검색 결과가 없습니다."

    결과 = ["검색 결과: %d건" % len(행들), ""]
    결과.extend(
        "%s | %s | %s" % (
            행.get(설정["날짜열"], ""),
            행.get(설정["분류열"], ""),
            행.get(설정["수치열"], ""),
        )
        for 행 in 행들
    )
    return "\n".join(결과)


def 정제(행들, 설정):
    """쓸 수 없는 행을 걸러 내고 (날짜, 분류, 수치) 목록으로 바꾼다."""
    남김 = []
    버림 = {"수치가 비어 있음": 0, "숫자가 아님": 0, "범위 밖": 0}

    for 행 in 행들:
        분류 = 행[설정["분류열"]]
        원값 = 행[설정["수치열"]]

        if 원값 is None or 원값.strip() == "":
            버림["수치가 비어 있음"] += 1
            continue

        try:
            if "~" in 원값:
                시작, 끝 = 원값.split("~")
                시작시, 시작분 = map(int, 시작.split(":"))
                끝시, 끝분 = map(int, 끝.split(":"))
                if not (
                    0 <= 시작시 < 24 and 0 <= 끝시 < 24
                    and 0 <= 시작분 < 60 and 0 <= 끝분 < 60
                ):
                    raise ValueError
                소요분 = (끝시 * 60 + 끝분 - 시작시 * 60 - 시작분) % (24 * 60)
                값 = 소요분 / 60
                if 값.is_integer():
                    값 = int(값)
            else:
                값 = int(원값)
        except ValueError:
            버림["숫자가 아님"] += 1
            continue

        if 값 < 0 or 값 > 설정["최댓값"]:
            버림["범위 밖"] += 1
            continue

        남김.append((행[설정["날짜열"]], 분류, 값))

    return 남김, 버림


def 전체_요약(행들, 설정):
    """전체 CSV의 유효 행과 분류별 통계를 요약 문자열로 만든다."""
    남김, 버림 = 정제(행들, 설정)
    집계 = {}

    for 기록 in 남김:
        분류, 값 = 기록[1], 기록[2]
        if 분류 not in 집계:
            집계[분류] = [0, 0, 값]
        집계[분류][0] += 값
        집계[분류][1] += 1
        집계[분류][2] = max(집계[분류][2], 값)

    단위 = 설정["단위"]
    요약 = [
        "전체 CSV 행 수: %d건" % len(행들),
        "분석 가능한 행 수: %d건" % len(남김),
        "제외한 행 수: %d건" % sum(버림.values()),
        "",
        "[분류별 요약]",
    ]

    if 집계:
        for 분류 in sorted(집계, key=lambda 항목: -집계[항목][0]):
            합계, 건수, 최댓값 = 집계[분류]
            요약.append(
                "%s: %s %s · %s건 · 최댓값 %s %s" % (
                    분류, format(합계, ","), 단위, 건수,
                    format(최댓값, ","), 단위)
            )
        전체합 = sum(통계[0] for 통계 in 집계.values())
        요약.extend(("", "전체 평균: %.1f %s" % (
            전체합 / len(남김), 단위)))
    else:
        요약.append("분석할 행이 없습니다.")

    return "\n".join(요약)


def 분석하고_출력하기(남김, 설정):
    """분류별 합계 · 건수 · 최댓값과 전체 평균을 화면에 찍는다."""
    단위 = 설정["단위"]

    집계 = {}
    for 날짜, 분류, 값 in 남김:
        if 분류 not in 집계:
            집계[분류] = [0, 0, 값]
        통계 = 집계[분류]
        통계[0] += 값
        통계[1] += 1
        통계[2] = max(통계[2], 값)

    for 위치, 제목, 표시단위 in (
        (0, "분류별 합계", 단위),
        (1, "분류별 건수", "건"),
        (2, "분류별 최댓값", 단위),
    ):
        print()
        print("[%s]" % 제목)
        for 분류 in sorted(집계, key=lambda k: -집계[k][위치]):
            print("  %-12s %10s %s" % (
                분류, format(집계[분류][위치], ","), 표시단위))

    print()
    if len(남김) > 0:
        전체합 = 0
        for 날짜, 분류, 값 in 남김:
            전체합 = 전체합 + 값
        print("전체 평균: %.1f %s" % (전체합 / len(남김), 단위))
    else:
        print("전체 평균: 분석할 행이 없습니다")


def main():
    설정 = config.설정()
    print("=== %s 분석 ===" % 설정["이름"])

    행들 = 읽기(설정["파일"])
    print("읽은 행 수: %d" % len(행들))

    남김, 버림 = 정제(행들, 설정)
    print("분석할 행 수: %d" % len(남김))
    print("버린 행 수: %d  (%s)" % (
        sum(버림.values()),
        " · ".join("%s %d" % (k, v) for k, v in 버림.items())))

    분석하고_출력하기(남김, 설정)


def 검색_화면():
    """전체 요약 창과 검색 창을 나란히 표시한다."""
    import tkinter as tk
    from tkinter import scrolledtext, ttk

    설정 = config.설정()
    행들 = 읽기(설정["파일"])

    요약창 = tk.Tk()
    요약창.title("%s 전체 요약" % 설정["이름"])

    요약텍스트 = scrolledtext.ScrolledText(요약창, wrap="word", height=18)
    요약텍스트.pack(fill="both", expand=True, padx=12, pady=12)
    요약텍스트.insert("1.0", 전체_요약(행들, 설정))
    요약텍스트.configure(state="disabled")

    검색창 = tk.Toplevel(요약창)
    검색창.title("%s 찾기" % 설정["이름"])

    ttk.Label(
        검색창, text="날짜, 구분, 시간에서 찾을 내용을 입력하세요."
    ).pack(anchor="w", padx=12, pady=(12, 6))

    입력줄 = ttk.Frame(검색창)
    입력줄.pack(fill="x", padx=12)

    검색어 = ttk.Entry(입력줄)
    검색어.pack(side="left", fill="x", expand=True)

    결과창 = scrolledtext.ScrolledText(검색창, wrap="word", height=14)
    결과창.pack(fill="both", expand=True, padx=12, pady=12)
    결과창.insert("1.0", "검색어를 입력한 뒤 찾기를 누르세요.")
    결과창.configure(state="disabled")

    def 검색(event=None):
        결과 = 찾기(행들, 검색어.get())
        결과창.configure(state="normal")
        결과창.delete("1.0", "end")
        결과창.insert("1.0", 검색결과_요약(결과, 설정))
        결과창.configure(state="disabled")
        if event is not None:
            return "break"

    ttk.Button(입력줄, text="찾기", command=검색).pack(side="left", padx=(8, 0))
    검색어.bind("<Return>", 검색)
    검색어.focus()

    화면너비 = 요약창.winfo_screenwidth()
    화면높이 = 요약창.winfo_screenheight()
    간격 = 12
    요약너비 = 420
    검색너비 = 480
    사용가능너비 = 화면너비 - 32
    if 요약너비 + 검색너비 + 간격 > 사용가능너비:
        요약너비 = max(320, int((사용가능너비 - 간격) * 0.45))
        검색너비 = max(320, 사용가능너비 - 간격 - 요약너비)

    전체너비 = 요약너비 + 간격 + 검색너비
    왼쪽 = max(0, (화면너비 - 전체너비) // 2)
    위쪽 = max(0, (화면높이 - 420) // 2)
    요약창.geometry("%dx420+%d+%d" % (요약너비, 왼쪽, 위쪽))
    검색창.geometry(
        "%dx420+%d+%d" % (검색너비, 왼쪽 + 요약너비 + 간격, 위쪽)
    )
    요약창.minsize(320, 280)
    검색창.minsize(320, 280)

    요약창.mainloop()


def 실행():
    parser = argparse.ArgumentParser(description="기록 CSV 분석 및 검색")
    parser.add_argument(
        "--search", action="store_true", help="검색 창을 엽니다"
    )
    args = parser.parse_args()

    if args.search:
        검색_화면()
    else:
        main()


if __name__ == "__main__":
    실행()
