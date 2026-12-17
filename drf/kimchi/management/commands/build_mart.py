"""
Mart 집계 실행 명령

    python manage.py build_mart                                   # 어제(KST)까지 최근 7일
    python manage.py build_mart --start 2026-12-01 --end 2026-12-07

먼저 기간 안 날짜의 Silver가 있어야 한다 (build_bronze → build_silver).
Silver가 없는 날은 0으로 채우고 어느 날짜인지 알려 준다 (많으면 앞 10일만 보여 준다).
기간은 최대 366일이다 (화면 통계 API와 같은 기준).

결과
- drf/lake/mart/<실행시각>/daily_inspection_summary.parquet (+ .json)
- drf/lake/mart/<실행시각>/daily_defect_summary.parquet (+ .json)
- kimchi_martsnapshot 1줄 (기간, 행 수, 합계, 검증 V1~V9 결과)
검증이 하나라도 FAIL이면 기록은 남기고 오류로 끝난다.
"""

from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from kimchi.mart import build_mart

MISSING_SHOWN = 10        # Silver가 없는 날짜를 터미널에 몇 개까지 보여 줄지


class Command(BaseCommand):
    help = "Silver에서 Mart 2종(daily_inspection_summary, daily_defect_summary)을 집계해 lake/mart/에 저장한다"

    def add_arguments(self, parser):
        parser.add_argument("--start", help="시작 날짜 YYYY-MM-DD (기본: end 6일 전)")
        parser.add_argument("--end", help="끝 날짜 YYYY-MM-DD (기본: 어제 KST)")

    def handle(self, *args, **options):
        try:
            end = (date.fromisoformat(options["end"]) if options["end"]
                   else timezone.localdate() - timedelta(days=1))   # 오늘은 아직 Silver가 없다
            start = date.fromisoformat(options["start"]) if options["start"] else end - timedelta(days=6)
        except ValueError:
            raise CommandError("--start, --end는 YYYY-MM-DD 형식으로 넣어 주세요")
        if start > end:
            raise CommandError("--start가 --end보다 늦습니다")
        if (end - start).days > 365:   # 화면 통계 API(views._parse_period)와 같은 기준
            raise CommandError("기간은 최대 366일입니다")

        snapshot = build_mart(start, end)
        s = snapshot.summary

        self.stdout.write(f"기간: {start} ~ {end}")
        self.stdout.write(f"원본: {s['source']}")
        missing = s["missing_silver_days"]
        if missing:
            shown = ", ".join(missing[:MISSING_SHOWN])
            if len(missing) > MISSING_SHOWN:
                shown += f" 외 {len(missing) - MISSING_SHOWN}일"
            self.stdout.write(self.style.WARNING(f"Silver가 없어서 0으로 채운 날짜 {len(missing)}일: {shown}"))
        self.stdout.write(f"저장: {snapshot.output_dir}/")
        self.stdout.write(f"원본 InferenceEvent: {snapshot.source_count}건")
        for name, info in s["marts"].items():
            self.stdout.write(f"  {name}: {info}")
        self.stdout.write("검증")
        for c in s["checks"]:
            detail = c.get("reason") or f"기대 {c['expected']} / 실제 {c['actual']}"
            self.stdout.write(f"  {c['result']:4s} {c['id']} {c['name']} ({detail})")
        self.stdout.write(f"MartSnapshot id={snapshot.id}")

        if not s["passed"]:
            raise CommandError("검증 실패 항목이 있습니다 (위 FAIL 확인)")
        self.stdout.write(self.style.SUCCESS("Mart 집계·검증 완료"))