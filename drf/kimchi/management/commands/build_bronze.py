"""
Bronze 내보내기 실행 명령

    python manage.py build_bronze                      # 어제(KST) 하루치
    python manage.py build_bronze --date 2026-12-07
    python manage.py build_bronze --date 2026-12-07 --force   # 이미 있어도 다시 만든다 (오늘 날짜도 허용)

결과
- drf/lake/bronze/<YYYYMMDD>/bronze_uploads.jsonl, bronze_jobs.jsonl, bronze_events.jsonl, bronze_detections.jsonl
- drf/lake/bronze/<YYYYMMDD>/_manifest.json (줄 수, 검증 결과)
검증이 하나라도 FAIL이면 오류로 끝난다.
"""

from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from kimchi.bronze import BronzeExists, build_bronze


class Command(BaseCommand):
    help = "운영 DB의 하루치 업로드·요청·결과·검출을 lake/bronze/<날짜>/에 JSONL로 내보낸다"

    def add_arguments(self, parser):
        parser.add_argument("--date", help="내보낼 날짜 YYYY-MM-DD (기본: 어제 KST)")
        parser.add_argument("--force", action="store_true",
                            help="그 날짜의 Bronze가 이미 있어도 다시 만든다. 아직 끝나지 않은 오늘 날짜도 허용한다")

    def handle(self, *args, **options):
        today = timezone.localdate()
        try:
            day = date.fromisoformat(options["date"]) if options["date"] else today - timedelta(days=1)
        except ValueError:
            raise CommandError("--date는 YYYY-MM-DD 형식으로 넣어 주세요")
        if day > today:
            raise CommandError("--date가 오늘보다 늦습니다")
        if day == today and not options["force"]:
            raise CommandError("오늘은 아직 끝나지 않았습니다. 내일 실행하거나 --force를 붙이세요")

        try:
            manifest = build_bronze(day, overwrite=options["force"])
        except BronzeExists as e:
            raise CommandError(f"{e}. Bronze는 만든 뒤 고치지 않습니다. 다시 만들려면 --force를 붙이세요")

        self.stdout.write(f"날짜: {manifest['date']} (KST)")
        self.stdout.write(f"저장: {manifest['output_dir']}/")
        for name, info in manifest["files"].items():
            self.stdout.write(f"  {info['file']}: {info['rows']}줄")
        self.stdout.write("검증")
        for c in manifest["checks"]:
            self.stdout.write(f"  {c['result']:4s} {c['name']} (DB {c['expected']} / 파일 {c['actual']})")

        if not manifest["passed"]:
            raise CommandError("검증 실패 항목이 있습니다 (위 FAIL 확인)")
        self.stdout.write(self.style.SUCCESS("Bronze 내보내기 완료"))