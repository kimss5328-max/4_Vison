"""
Silver 정제 실행 명령

    python manage.py build_silver                      # 어제(KST) 하루치
    python manage.py build_silver --date 2026-12-07
    python manage.py build_silver --date 2026-12-07 --force   # 이미 있어도 다시 만든다

먼저 같은 날짜의 Bronze가 있어야 한다 (python manage.py build_bronze).

결과
- drf/lake/silver/<YYYYMMDD>/silver_inspection_events.parquet, silver_detections.parquet
- drf/lake/silver/<YYYYMMDD>/_manifest.json (행 수, 걸러낸 사유, 검증 S1~S5)
검증이 하나라도 FAIL이면 오류로 끝난다.
"""

from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from kimchi.silver import BronzeNotReady, SilverExists, build_silver


class Command(BaseCommand):
    help = "lake/bronze/<날짜>/의 JSONL을 정리해 lake/silver/<날짜>/에 Parquet로 저장한다"

    def add_arguments(self, parser):
        parser.add_argument("--date", help="정리할 날짜 YYYY-MM-DD (기본: 어제 KST)")
        parser.add_argument("--force", action="store_true", help="그 날짜의 Silver가 이미 있어도 다시 만든다")

    def handle(self, *args, **options):
        try:
            day = date.fromisoformat(options["date"]) if options["date"] else timezone.localdate() - timedelta(days=1)
        except ValueError:
            raise CommandError("--date는 YYYY-MM-DD 형식으로 넣어 주세요")

        try:
            manifest = build_silver(day, overwrite=options["force"])
        except BronzeNotReady as e:
            raise CommandError(str(e))
        except SilverExists as e:
            raise CommandError(f"{e}. 다시 만들려면 --force를 붙이세요")

        self.stdout.write(f"날짜: {manifest['date']} (KST)")
        self.stdout.write(f"원본: {manifest['source']}/")
        self.stdout.write(f"저장: {manifest['output_dir']}/")
        for info in manifest["files"].values():
            rejected = sum(info["rejected"].values())
            self.stdout.write(f"  {info['file']}: Bronze {info['bronze_rows']}줄 → {info['rows']}행 (걸러냄 {rejected})")
            for reason, n in info["rejected"].items():
                self.stdout.write(f"    - {reason}: {n}")
        self.stdout.write("검증")
        for c in manifest["checks"]:
            self.stdout.write(f"  {c['result']:4s} {c['name']} (기대 {c['expected']} / 실제 {c['actual']})")

        if not manifest["passed"]:
            raise CommandError("검증 실패 항목이 있습니다 (위 FAIL 확인)")
        self.stdout.write(self.style.SUCCESS("Silver 정제 완료"))