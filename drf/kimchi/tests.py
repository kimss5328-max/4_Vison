"""
kimchi 테스트 — 이미지 목록 페이지네이션 (API-03, 12/10)

실행: python manage.py test kimchi
- 테스트용 DB를 새로 만들어 migration 0001~0011을 적용한 뒤 실행하고, 끝나면 지운다 (내 db.sqlite3는 건드리지 않음)
- 이미지 파일은 만들지 않고 DB 줄만 넣는다 (목록 API는 파일을 읽지 않음)
"""

import tempfile   # 업로드 테스트용 임시 media 폴더 (12/15)
from datetime import timedelta   # fail_stale 테스트 (12/16)
import unittest.mock as mock   # 비동기 테스트: AI 서버·대기열 대신 (12/16)
import uuid
from pathlib import Path   # Lake 테스트 (12/16)

from django.core.files.uploadedfile import SimpleUploadedFile   # (12/15)
from django.db import connection
from django.test import TestCase, override_settings   # override_settings 추가 (12/15)
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from .models import AIModel, DetectionResult, InferenceEvent, InspectionJob, UploadedImage, User
from .views import IMAGE_PAGE_SIZE

URL = "/inspector/images/"


class ImageListPaginationTest(TestCase):
    """GET /inspector/images/ — page 없으면 전체(기존 그대로), page 있으면 20장씩"""

    def setUp(self):
        self.user = User.objects.create_user(username="worker_t", password="pw-test-1234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    # ---------- 준비 도우미 ----------
    def make_images(self, n, folder="line1", user=None):
        """이미지 n장을 DB에만 만든다. id 오름차순으로 돌려준다"""
        user = user or self.user
        UploadedImage.objects.bulk_create([
            UploadedImage(user=user, folder_name=folder, original_name=f"{folder}_{i}.jpg",
                          file_path=f"inspector/2026/12/10/{folder}_{i}.jpg")
            for i in range(n)
        ])
        return list(UploadedImage.objects.filter(user=user, folder_name=folder).order_by("id"))

    def add_result(self, image, decision):
        """이미지에 성공한 검사 결과 1건을 붙인다 (Job SUCCESS + InferenceEvent)"""
        job = InspectionJob.objects.create(request_id=f"req-{uuid.uuid4()}", user=self.user,
                                           image=image, status="SUCCESS")
        InferenceEvent.objects.create(event_id=f"evt-{uuid.uuid4()}", job=job, decision=decision,
                                      threshold=0.5, ai_model=AIModel.objects.get(model_key="kimchi_yolo_v4_1s"))

    def assert_error(self, res, status, code):
        self.assertEqual(res.status_code, status)
        self.assertEqual(res.json()["error"]["code"], code)

    # ---------- 1. page 없으면 전체 (기존 응답 그대로) ----------
    def test_without_page_returns_all(self):
        self.make_images(25)
        data = self.client.get(URL).json()
        self.assertEqual(list(data.keys()), ["count", "images"])   # 기존 키 그대로 (09 5-4)
        self.assertEqual(data["count"], 25)
        self.assertEqual(len(data["images"]), 25)

    # ---------- 2. 첫 페이지 ----------
    def test_first_page(self):
        self.make_images(50)
        data = self.client.get(URL + "?page=1").json()
        self.assertEqual(list(data.keys()), ["count", "page", "total_pages", "images"])
        self.assertEqual(data["count"], 50)                       # 전체 장수
        self.assertEqual(data["page"], 1)
        self.assertEqual(data["total_pages"], 3)
        self.assertEqual(len(data["images"]), IMAGE_PAGE_SIZE)   # 20장
        self.assertEqual(list(data["images"][0].keys()),
                         ["id", "folder_name", "original_name", "file_path", "uploaded_at", "decision"])

    # ---------- 3. 마지막 페이지 + 전체를 돌면 빠짐·중복 없음 ----------
    def test_last_page_and_no_duplicates(self):
        images = self.make_images(50)
        last = self.client.get(URL + "?page=3").json()
        self.assertEqual(len(last["images"]), 10)
        self.assertEqual(last["page"], 3)

        seen = []
        for page in (1, 2, 3):
            seen += [img["id"] for img in self.client.get(URL + f"?page={page}").json()["images"]]
        self.assertEqual(seen, [img.id for img in images])       # 오래된 것부터, 빠짐·중복 없음
        self.assertEqual(seen, [img["id"] for img in self.client.get(URL).json()["images"]])  # page 없을 때와 같은 순서

    # ---------- 4. 없는 페이지 ----------
    def test_page_not_found(self):
        self.make_images(5)
        for page in ("2", "abc", "0", "-1"):
            with self.subTest(page=page):
                self.assert_error(self.client.get(URL + f"?page={page}"), 404, "PAGE_NOT_FOUND")

    # ---------- 5. 폴더 필터와 같이 ----------
    def test_folder_filter(self):
        self.make_images(25, folder="a")
        self.make_images(5, folder="b")
        data = self.client.get(URL + "?folder_name=b&page=1").json()
        self.assertEqual(data["count"], 5)
        self.assertTrue(all(img["folder_name"] == "b" for img in data["images"]))
        self.assertEqual(data["total_pages"], 1)

    # ---------- 6. 이미지가 없는 사용자 ----------
    def test_empty_list(self):
        res = self.client.get(URL + "?page=1")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"count": 0, "page": 1, "total_pages": 1, "images": []})

    # ---------- 7. 비로그인 ----------
    def test_login_required(self):
        self.assert_error(APIClient().get(URL + "?page=1"), 401, "LOGIN_REQUIRED")

    # ---------- 8. 본인 이미지만 ----------
    def test_only_my_images(self):
        other = User.objects.create_user(username="other_t", password="pw-test-1234")
        self.make_images(7, user=other)
        self.make_images(3)
        self.assertEqual(self.client.get(URL + "?page=1").json()["count"], 3)

    # ---------- 9. 판정 값 = latest_success_event() ----------
    def test_decision_matches_latest_success_event(self):
        images = self.make_images(25)
        for img in images[:5]:
            self.add_result(img, "NG")
        for img in images[5:8]:
            self.add_result(img, "OK")
        seen = {}
        for page in (1, 2):
            for item in self.client.get(URL + f"?page={page}").json()["images"]:
                seen[item["id"]] = item["decision"]
        for img in images:
            event = img.latest_success_event()
            self.assertEqual(seen[img.id], event.decision if event else None)

    # ---------- 10. 한 페이지 쿼리 수가 전체 장수와 관계없이 일정 ----------
    def test_query_count_does_not_grow_with_total(self):
        self.make_images(20, folder="small")
        with CaptureQueriesContext(connection) as small:
            self.client.get(URL + "?folder_name=small&page=1")
        self.make_images(200, folder="big")
        with CaptureQueriesContext(connection) as big:
            self.client.get(URL + "?folder_name=big&page=1")
        self.assertEqual(len(small), len(big))   # 20장이든 200장이든 한 페이지 쿼리 수는 같다

    # ---------- 11. 중복 확인용: 폴더 목록은 page 없이 전체 ----------
    def test_folder_without_page_for_duplicate_check(self):
        self.make_images(30, folder="dup")
        self.make_images(5, folder="etc")
        data = self.client.get(URL + "?folder_name=dup").json()
        self.assertEqual(data["count"], 30)
        self.assertEqual({img["original_name"] for img in data["images"]}, {f"dup_{i}.jpg" for i in range(30)})

class LogoutTokenTest(TestCase):
    """POST /accounts/logout/ — 세션은 끊고, JWT는 앱이 지워야 한다고 알려 준다 (V-4, 12/14)"""

    def setUp(self):
        User.objects.create_user(username="logout_t", password="pw-test-1234")

    def token(self):
        res = APIClient().post("/api/accounts/token/",
                               {"username": "logout_t", "password": "pw-test-1234"}, format="json")
        return res.json()["access"]

    # [장치 연결 시 해제, V-4] views.py logout_view의 JWT 분기와 함께 푼다
    # # ---------- 12. JWT 로그아웃: 200 + token_revoked false, 토큰은 계속 유효 ----------
    # def test_jwt_logout_tells_token_not_revoked(self):
    #     client = APIClient()
    #     client.credentials(HTTP_AUTHORIZATION="Bearer " + self.token())
    #     res = client.post("/accounts/logout/")
    #     self.assertEqual(res.status_code, 200)
    #     self.assertIs(res.json()["token_revoked"], False)
    #     self.assertEqual(client.get(URL).status_code, 200)   # 서버는 토큰을 끊지 않는다

    # ---------- 13. 세션 로그아웃: 기존 그대로 (키 message만, 이후 401) ----------
    def test_session_logout_unchanged(self):
        client = APIClient()
        client.post("/accounts/login/", {"username": "logout_t", "password": "pw-test-1234"}, format="json")
        res = client.post("/accounts/logout/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"message": "로그아웃되었습니다"})
        self.assertEqual(client.get(URL).status_code, 401)

class UploadDuplicateTest(TestCase):
    """POST /inspector/images/ — 내가 이미 올린 파일명은 폴더와 상관없이 건너뛴다 (12/15)"""

    def setUp(self):
        self.user = User.objects.create_user(username="upload_t", password="pw-test-1234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.media = override_settings(MEDIA_ROOT=tempfile.mkdtemp())   # 테스트 파일은 임시 폴더에 (내 media는 그대로)
        self.media.enable()

    def tearDown(self):
        self.media.disable()

    def upload(self, folder, *names):
        files = [SimpleUploadedFile(n, b"fake", content_type="image/jpeg") for n in names]
        return self.client.post(URL, {"folder_name": folder, "images": files}, format="multipart")

    # ---------- 13. 다른 폴더라도 같은 파일명은 건너뜀, 새 파일만 저장 ----------
    def test_skip_same_name_in_other_folder(self):
        self.assertEqual(self.upload("kimchi_img", "a.jpg").status_code, 201)
        res = self.upload("upload", "a.jpg", "b.jpg")
        self.assertEqual(res.status_code, 201)
        self.assertEqual((res.json()["count"], res.json()["skipped"]), (1, 1))
        self.assertEqual(res.json()["skipped_names"], ["a.jpg"])
        self.assertEqual(UploadedImage.objects.filter(original_name="a.jpg").count(), 1)

    # ---------- 14. 전부 이미 있으면 200 + count 0 ----------
    def test_all_skipped(self):
        self.upload("upload", "a.jpg")
        res = self.upload("upload", "a.jpg")
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.json()["count"], res.json()["skipped"]), (0, 1))

# =============================================================================
# 비동기 검사 (12/16 10회차) — Redis·Celery worker·AI 서버 없이 돈다
#   - 뷰 테스트: run_inspection.delay를 mock해서 대기열에 넣는 것만 확인
#   - worker 테스트: 작업 함수를 직접 부르고 AI 응답은 mock
# =============================================================================
MEDIA = tempfile.mkdtemp()

AI_OK = {
    "model_key": "kimchi_yolo_v4_1s",
    "inference_ms": 14.2,
    "detections": [
        {"class_id": 1, "label": "플라스틱·돌·금속류", "confidence": 0.81, "box": [1, 2, 3, 4]},
        {"class_id": 0, "label": "나뭇잎·종이류", "confidence": 0.20, "box": [5, 6, 7, 8]},
    ],
}


@override_settings(MEDIA_ROOT=MEDIA)
class AsyncInspectBase(TestCase):
    """검사 요청·worker 테스트가 함께 쓰는 준비"""

    def setUp(self):
        self.user = User.objects.create_user(username="worker1", password="pw-test-1234")
        self.other = User.objects.create_user(username="worker2", password="pw-test-1234")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def make_image(self, name="a.jpg", owner=None):
        from django.core.files.storage import default_storage
        path = default_storage.save(f"t/{uuid.uuid4()}.jpg", SimpleUploadedFile(name, b"\xff\xd8fake"))
        return UploadedImage.objects.create(user=owner or self.user, folder_name="upload",
                                            original_name=name, file_path=path)

    def accept(self, image, request_id=None):
        """검사 요청. 대기열에는 넣지 않는다 (worker는 테스트에서 직접 부른다)"""
        body = {"image_id": image.id}
        if request_id:
            body["request_id"] = request_id
        with mock.patch("kimchi.views.run_inspection.delay"):
            return self.client.post("/inspector/inspect/", body, format="json")


class InspectAcceptTest(AsyncInspectBase):
    """4 inspect — 접수만 하고 202 (12/16 비동기)"""

    def test_accept_202(self):
        image = self.make_image()
        with mock.patch("kimchi.views.run_inspection.delay") as delay:
            res = self.client.post("/inspector/inspect/", {"image_id": image.id}, format="json")
        self.assertEqual(res.status_code, 202)
        self.assertEqual(res.json()["status"], "PENDING")
        job = InspectionJob.objects.get(image=image)
        self.assertEqual(res.json()["job_id"], str(job.pk))
        delay.assert_called_once_with(str(job.pk))      # 대기열에 job_id만 넣는다

    def test_duplicate_request_id_409(self):
        self.accept(self.make_image("a.jpg"), request_id="req-same")
        res = self.accept(self.make_image("b.jpg"), request_id="req-same")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"]["code"], "DUPLICATE_REQUEST")

    def test_image_not_mine_404(self):
        res = self.accept(self.make_image("x.jpg", owner=self.other))
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["error"]["code"], "IMAGE_NOT_FOUND")

    def test_queue_down_503_and_job_failed(self):
        """대기열에 넣지 못하면 PENDING으로 남기지 않는다"""
        image = self.make_image()
        with mock.patch("kimchi.views.run_inspection.delay", side_effect=OSError("redis down")):
            res = self.client.post("/inspector/inspect/", {"image_id": image.id}, format="json")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["error"]["code"], "QUEUE_UNAVAILABLE")
        self.assertEqual(InspectionJob.objects.get(image=image).status, "FAILED")


class RunInspectionTaskTest(AsyncInspectBase):
    """kimchi.tasks.run_inspection — worker가 하는 일"""

    def run_task(self, job, ai=AI_OK, side_effect=None):
        from kimchi import tasks
        patch = {"side_effect": side_effect} if side_effect else {"return_value": ai}
        with mock.patch.object(tasks, "request_predict", **patch):
            tasks.run_inspection(str(job.pk))
        job.refresh_from_db()
        return job

    def new_job(self, name="a.jpg"):
        image = self.make_image(name)
        self.accept(image)
        return InspectionJob.objects.get(image=image)

    def test_success(self):
        job = self.run_task(self.new_job())
        self.assertEqual(job.status, "SUCCESS")
        event = InferenceEvent.objects.get(job=job)
        self.assertEqual(event.decision, "NG")                 # 0.81 >= 0.5
        self.assertEqual(DetectionResult.objects.filter(inference_event=event).count(), 2)  # 기준 미달도 저장
        self.assertEqual(job.durations_ms["inference"], 14.2)

    def test_ai_server_down_failed(self):
        from ai_gateway.services import ApiError
        job = self.run_task(self.new_job(), side_effect=ApiError(503, "AI_SERVER_DOWN", "AI 서버에 연결할 수 없습니다"))
        self.assertEqual(job.status, "FAILED")
        self.assertFalse(InferenceEvent.objects.filter(job=job).exists())

    def test_unknown_model_key_failed(self):
        job = self.run_task(self.new_job(), ai={**AI_OK, "model_key": "없는모델"})
        self.assertEqual(job.status, "FAILED")

    def test_bad_detections_failed(self):
        job = self.run_task(self.new_job(), ai={**AI_OK, "detections": [{"class_id": 1, "label": "x",
                                                                        "confidence": 0.9, "box": [1, 2]}]})
        self.assertEqual(job.status, "FAILED")

    def test_already_taken_is_skipped(self):
        """PENDING이 아니면 건너뛴다 (같은 job이 두 번 들어와도 한 번만 처리)"""
        job = self.run_task(self.new_job())
        before = InferenceEvent.objects.get(job=job).pk
        self.run_task(job)
        self.assertEqual(InferenceEvent.objects.get(job=job).pk, before)
        self.assertEqual(InferenceEvent.objects.filter(job=job).count(), 1)

    def test_never_left_pending_or_running(self):
        from ai_gateway.services import ApiError
        self.run_task(self.new_job("a.jpg"))
        self.run_task(self.new_job("b.jpg"), side_effect=ApiError(504, "AI_TIMEOUT", "시간 초과"))
        self.run_task(self.new_job("c.jpg"), ai={**AI_OK, "model_key": "없는모델"})
        self.assertEqual(InspectionJob.objects.filter(status__in=["PENDING", "RUNNING"]).count(), 0)


class InspectStatusTest(AsyncInspectBase):
    """4-2 inspect_status — 화면이 1초마다 부르는 상태 조회"""

    def setUp(self):
        super().setUp()
        self.image = self.make_image()
        self.job_id = self.accept(self.image).json()["job_id"]

    def get(self, job_id=None, user=None):
        client = APIClient()
        client.force_authenticate(user=user or self.user)
        return client.get(f"/inspector/inspect/{job_id or self.job_id}/")

    def test_pending(self):
        res = self.get()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "PENDING")

    def test_success_body_same_as_sync(self):
        """끝나면 동기 때 201과 같은 본문 + status"""
        from kimchi import tasks
        with mock.patch.object(tasks, "request_predict", return_value=AI_OK):
            tasks.run_inspection(self.job_id)
        data = self.get().json()
        self.assertEqual(data["status"], "SUCCESS")
        self.assertEqual(data["decision"], "NG")
        self.assertFalse(data["already_inspected"])
        for key in ("event_id", "threshold", "detections", "class_list", "class_all"):
            self.assertIn(key, data)
        self.assertEqual(data["class_all"]["below_threshold"], 1)   # 0.20은 기준 미달

    def test_failed_body(self):
        from ai_gateway.services import ApiError
        from kimchi import tasks
        with mock.patch.object(tasks, "request_predict",
                               side_effect=ApiError(503, "AI_SERVER_DOWN", "연결 실패")):
            tasks.run_inspection(self.job_id)
        data = self.get().json()
        self.assertEqual(data["status"], "FAILED")               # FAILED도 200으로 온다
        self.assertEqual(data["error"]["code"], "INSPECT_FAILED")

    def test_other_users_job_404(self):
        res = self.get(user=self.other)
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["error"]["code"], "JOB_NOT_FOUND")

    def test_unknown_job_404(self):
        self.assertEqual(self.get(job_id=uuid.uuid4()).status_code, 404)

    def test_already_inspected_returns_200(self):
        """이미 검사한 이미지는 접수하지 않고 저장된 결과를 준다 (동기 때와 같다)"""
        from kimchi import tasks
        with mock.patch.object(tasks, "request_predict", return_value=AI_OK):
            tasks.run_inspection(self.job_id)
        res = self.accept(self.image)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["already_inspected"])


# =============================================================================
# Lake 파이프라인 (Bronze → Silver → Mart) — 12/16 추가
#   운영 DB에 하루치를 만들고 세 단계를 이어서 돌려 검증 항목이 모두 통과하는지 본다.
#   계산을 일부러 틀리게 바꾸면 이 테스트가 잡는다.
# =============================================================================
@override_settings(MEDIA_ROOT=MEDIA)
class LakePipelineTest(TestCase):
    """build_bronze → build_silver → build_mart가 끝까지 통과하는지"""

    def setUp(self):
        from datetime import datetime, timedelta
        from kimchi.mart import KST
        self.root = Path(tempfile.mkdtemp())
        self.day = timezone.localdate() - timedelta(days=1)       # Bronze는 어제까지만 만든다
        user = User.objects.create_user(username="lake1", password="pw-test-1234")
        model = AIModel.objects.get(status="ACTIVE")
        for i, decision in enumerate(["OK", "NG", "NG", "UNKNOWN", "OK"]):
            moment = datetime(self.day.year, self.day.month, self.day.day, 9, i, tzinfo=KST)
            image = UploadedImage.objects.create(user=user, folder_name="lake",
                                                 original_name=f"{i}.jpg", file_path="x.jpg")
            UploadedImage.objects.filter(pk=image.pk).update(uploaded_at=moment)
            job = InspectionJob.objects.create(user=user, image=image, request_id=f"lake-{i}",
                                               status="SUCCESS",
                                               durations_ms={"ai_http": 40, "inference": 10.0 + i, "total": 60})
            InspectionJob.objects.filter(pk=job.pk).update(created_at=moment)
            event = InferenceEvent.objects.create(job=job, ai_model=model, decision=decision,
                                                  threshold=0.5, event_id=f"lake-e{i}", recorded_at=moment)
            if decision == "NG":
                DetectionResult.objects.create(inference_event=event, class_id=1, label="플라스틱·돌·금속류",
                                               confidence=0.9, box=[1, 2, 3, 4], is_valid=True)
            if decision == "UNKNOWN":
                DetectionResult.objects.create(inference_event=event, class_id=5, label="병해·갈변",
                                               confidence=0.1, box=[1, 2, 3, 4], is_valid=False)

    def test_bronze_silver_mart_all_pass(self):
        from kimchi import bronze, mart, silver
        bronze_manifest = bronze.build_bronze(self.day, root=self.root / "bronze")
        self.assertTrue(bronze_manifest["passed"], bronze_manifest["checks"])
        self.assertEqual(bronze_manifest["files"]["bronze_events"]["rows"], 5)

        silver_manifest = silver.build_silver(self.day, bronze_root=self.root / "bronze",
                                              root=self.root / "silver")
        self.assertTrue(silver_manifest["passed"], silver_manifest["checks"])
        self.assertEqual(silver_manifest["files"]["silver_inspection_events"]["rows"], 5)
        self.assertEqual(silver_manifest["files"]["silver_inspection_events"]["rejected"], {})

        snapshot = mart.build_mart(self.day, self.day, root=self.root / "mart",
                                   silver_root=self.root / "silver")
        failed = [c for c in snapshot.summary["checks"] if c["result"] == "FAIL"]
        self.assertTrue(snapshot.summary["passed"], failed)
        self.assertEqual(snapshot.summary["missing_silver_days"], [])

        row = snapshot.summary["marts"]["daily_inspection_summary"]
        self.assertEqual(row["rows"], 1)
        self.assertEqual(row["total_count"], 5)
        self.assertEqual(snapshot.summary["marts"]["daily_defect_summary"]["detect_count"], 2)

    def test_screen_stats_match_mart(self):
        """화면 통계(운영 DB)와 Mart(Silver)가 같은 숫자를 낸다 — V8·V9가 보는 것"""
        from kimchi import bronze, mart, silver
        bronze.build_bronze(self.day, root=self.root / "bronze")
        silver.build_silver(self.day, bronze_root=self.root / "bronze", root=self.root / "silver")
        mart.build_mart(self.day, self.day, root=self.root / "mart", silver_root=self.root / "silver")

        screen = mart.inspection_summary(self.day, self.day)[0]
        self.assertEqual((screen["ok_count"], screen["ng_count"], screen["unknown_count"]), (2, 2, 1))
        self.assertEqual(screen["total_count"], 5)
        self.assertEqual(screen["avg_inference_ms"], 12.0)        # 10,11,12,13,14의 평균

    def test_silver_rejects_bad_rows(self):
        """Bronze가 오염돼 있으면 Silver가 걸러내고 사유를 남긴다"""
        import json
        from kimchi import bronze, silver
        bronze.build_bronze(self.day, root=self.root / "bronze")
        day_dir = self.root / "bronze" / self.day.strftime("%Y%m%d")
        path = day_dir / "bronze_events.jsonl"
        rows = [json.loads(line) for line in path.open(encoding="utf-8")]
        rows.append({**rows[0], "decision": "틀린값"})              # 판정이 OK·NG·UNKNOWN이 아님
        rows.append({**rows[1], "event_id": rows[0]["event_id"]})  # event_id 중복
        with path.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

        manifest = silver.build_silver(self.day, bronze_root=self.root / "bronze",
                                       root=self.root / "silver")
        self.assertEqual(manifest["files"]["silver_inspection_events"]["rows"], 5)   # 늘지 않는다
        self.assertEqual(sum(manifest["files"]["silver_inspection_events"]["rejected"].values()), 2)
        self.assertTrue(manifest["passed"])          # S1이 "줄 수 = 행 수 + 걸러낸 수"를 확인

    def test_silver_requires_bronze(self):
        from kimchi import silver
        with self.assertRaises(silver.BronzeNotReady):
            silver.build_silver(self.day, bronze_root=self.root / "none", root=self.root / "silver")


class FailStaleTest(AsyncInspectBase):
    """InspectionJob.fail_stale — 오래된 PENDING·RUNNING만 FAILED로 (12/16 비동기 개정)

    비동기에서 PENDING은 "큐에서 대기 중", RUNNING은 "검사 중"이라 둘 다 정상 상태다.
    기준 시간을 넘긴 것만 죽은 요청으로 본다.
    """

    def make_job(self, status, minutes_ago):
        """status 상태로 minutes_ago분 전에 만들어진 Job 1건"""
        job = InspectionJob.objects.create(
            request_id=f"req-{uuid.uuid4()}", user=self.user,
            image=self.make_image(), status=status,
        )
        # created_at은 auto_now_add라 만든 뒤에 직접 바꾼다
        InspectionJob.objects.filter(pk=job.pk).update(
            created_at=timezone.now() - timedelta(minutes=minutes_ago))
        return job

    def status_of(self, job):
        return InspectionJob.objects.get(pk=job.pk).status

    @override_settings(INSPECT_STALE_MINUTES=10)
    def test_old_pending_fails(self):
        """10분을 넘긴 PENDING은 FAILED (worker를 안 켰거나 큐가 죽은 경우)"""
        job = self.make_job("PENDING", minutes_ago=11)
        self.assertEqual(InspectionJob.fail_stale(), 1)
        self.assertEqual(self.status_of(job), "FAILED")

    @override_settings(INSPECT_STALE_MINUTES=10)
    def test_old_running_fails(self):
        """10분을 넘긴 RUNNING도 FAILED (worker가 검사 도중 죽은 경우) — 12/16 추가"""
        job = self.make_job("RUNNING", minutes_ago=11)
        self.assertEqual(InspectionJob.fail_stale(), 1)
        self.assertEqual(self.status_of(job), "FAILED")

    @override_settings(INSPECT_STALE_MINUTES=10)
    def test_fresh_pending_survives(self):
        """방금 들어온 PENDING은 그대로 둔다 (큐에서 기다리는 정상 요청)

        12/16 이전에는 서버를 켤 때 minutes=0으로 불러 이것까지 FAILED가 됐다.
        runserver는 코드를 고칠 때마다 재시작하므로 개발 중에 검사가 죽는 원인이었다.
        """
        pending = self.make_job("PENDING", minutes_ago=0)
        running = self.make_job("RUNNING", minutes_ago=1)
        self.assertEqual(InspectionJob.fail_stale(), 0)
        self.assertEqual(self.status_of(pending), "PENDING")
        self.assertEqual(self.status_of(running), "RUNNING")

    @override_settings(INSPECT_STALE_MINUTES=10)
    def test_finished_jobs_untouched(self):
        """끝난 Job은 아무리 오래돼도 건드리지 않는다"""
        success = self.make_job("SUCCESS", minutes_ago=600)
        failed = self.make_job("FAILED", minutes_ago=600)
        self.assertEqual(InspectionJob.fail_stale(), 0)
        self.assertEqual(self.status_of(success), "SUCCESS")
        self.assertEqual(self.status_of(failed), "FAILED")


@override_settings(PI_READ_TOKEN="pi-test-token")
class RecentJobsTest(TestCase):
    """GET /api/jobs/ — Raspberry Pi 신호등이 읽는 최근 검사 결과 (12/30)"""

    def setUp(self):
        self.user = User.objects.create_user(username="worker_pi", password="pw-test-1234")
        self.client = APIClient()

    def get(self, auth="Bearer pi-test-token"):
        headers = {"HTTP_AUTHORIZATION": auth} if auth is not None else {}
        return self.client.get("/api/jobs/", **headers)

    def make_job(self, status, decision=None, minutes_ago=0):
        image = UploadedImage.objects.create(user=self.user, folder_name="pi",
                                             original_name=f"{uuid.uuid4()}.jpg", file_path="x.jpg")
        job = InspectionJob.objects.create(request_id=f"req-{uuid.uuid4()}", user=self.user,
                                           image=image, status=status)
        InspectionJob.objects.filter(pk=job.pk).update(
            created_at=timezone.now() - timedelta(minutes=minutes_ago))
        if decision:
            InferenceEvent.objects.create(event_id=f"evt-{uuid.uuid4()}", job=job, decision=decision,
                                          threshold=0.5,
                                          ai_model=AIModel.objects.get(model_key="kimchi_yolo_v4_1s"))
        return job

    def assert_401(self, res):
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "INVALID_PI_TOKEN")

    def test_latest_first(self):
        """최신순이고 필드는 id·status·decision 세 개뿐"""
        ok = self.make_job("SUCCESS", "OK", minutes_ago=2)
        ng = self.make_job("SUCCESS", "NG", minutes_ago=1)
        res = self.get()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), [
            {"id": str(ng.pk), "status": "SUCCESS", "decision": "NG"},
            {"id": str(ok.pk), "status": "SUCCESS", "decision": "OK"},
        ])

    def test_unfinished_and_failed_have_no_decision(self):
        """검사 중·실패는 decision이 null (실패를 NG로 보이지 않는다)"""
        for status in ("PENDING", "RUNNING", "FAILED"):
            job = self.make_job(status)
            self.assertEqual(self.get().json()[0],
                             {"id": str(job.pk), "status": status, "decision": None})

    def test_unknown_decision(self):
        self.make_job("SUCCESS", "UNKNOWN")
        self.assertEqual(self.get().json()[0]["decision"], "UNKNOWN")

    def test_empty_list(self):
        res = self.get()
        self.assertEqual((res.status_code, res.json()), (200, []))

    def test_limit_and_one_query(self):
        """검사가 많아도 10건만, DB 조회는 1번"""
        for i in range(12):
            self.make_job("SUCCESS", "OK", minutes_ago=i)
        with CaptureQueriesContext(connection) as queries:
            res = self.get()
        self.assertEqual(len(res.json()), 10)
        self.assertEqual(len(queries), 1)

    def test_wrong_token_is_401(self):
        self.make_job("SUCCESS", "NG")
        for auth in (None, "", "Bearer", "Bearer ", "Bearer wrong", "pi-test-token", "Basic pi-test-token"):
            with self.subTest(auth=auth):
                self.assert_401(self.get(auth))

    @override_settings(PI_READ_TOKEN="")
    def test_empty_server_token_blocks_all(self):
        """서버에 토큰을 설정하지 않으면 빈 토큰으로도 열리지 않는다"""
        for auth in (None, "Bearer", "Bearer ", "Bearer pi-test-token"):
            with self.subTest(auth=auth):
                self.assert_401(self.get(auth))

    def test_read_only(self):
        res = self.client.post("/api/jobs/", HTTP_AUTHORIZATION="Bearer pi-test-token")
        self.assertEqual(res.status_code, 405)

    def test_pi_token_does_not_open_other_api(self):
        """Pi 토큰으로는 다른 API를 쓸 수 없다"""
        res = self.client.get(URL, HTTP_AUTHORIZATION="Bearer pi-test-token")
        self.assertEqual(res.status_code, 401)


# =============================================================================
# (12/31) 16-4 Lakehouse 자동 갱신 — 검사 1건 → Bronze → Silver → Gold → 대시보드 통계 +1
# =============================================================================
@override_settings(MEDIA_ROOT=MEDIA)
class LakehouseRefreshTest(TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.user = User.objects.create_user(username="gold1", password="pw-test-1234")
        self.model = AIModel.objects.get(status="ACTIVE")
        self.n = 0
        for decision in ["OK", "NG"]:
            self.add_result(decision)

    def add_result(self, decision):
        """오늘 검사 결과 1건 (카메라 검사 1건과 같은 모양)"""
        i = self.n
        self.n += 1
        image = UploadedImage.objects.create(user=self.user, folder_name="camera",
                                             original_name=f"cam{i}.jpg", file_path="x.jpg")
        job = InspectionJob.objects.create(user=self.user, image=image, request_id=f"gold-{i}",
                                           status="SUCCESS",
                                           durations_ms={"ai_http": 900, "inference": 700.0, "total": 920})
        event = InferenceEvent.objects.create(job=job, ai_model=self.model, decision=decision,
                                              threshold=0.5, event_id=f"gold-e{i}", recorded_at=timezone.now())
        if decision == "NG":
            DetectionResult.objects.create(inference_event=event, class_id=0, label="나뭇잎·종이류",
                                           confidence=0.9, box=[1, 2, 3, 4], is_valid=True)
        return job

    def refresh(self):
        from kimchi.lakehouse import refresh_lakehouse
        return refresh_lakehouse(bronze_root=self.root / "bronze", silver_root=self.root / "silver",
                                 mart_root=self.root / "mart")

    def test_refresh_then_skip_then_plus_one(self):
        first = self.refresh()
        self.assertFalse(first["skipped"])
        self.assertTrue(first["passed"])
        self.assertEqual((first["today_bronze_rows"], first["today_silver_rows"], first["gold_total"]), (2, 2, 2))

        self.assertTrue(self.refresh()["skipped"])          # 새 결과가 없으면 Gold를 다시 만들지 않는다

        self.add_result("NG")                               # 카메라 검사 1건 더
        third = self.refresh()
        self.assertFalse(third["skipped"])
        self.assertEqual(third["gold_total"], 3)            # Gold 검사량 +1

    def test_dashboard_stats_reads_gold(self):
        from datetime import timedelta
        from kimchi.models import MartSnapshot
        director = User.objects.create_superuser(username="boss1", password="pw-test-1234")
        client = APIClient()
        client.force_authenticate(director)
        today = timezone.localdate()
        url = f"/dashboard/stats/?start={today - timedelta(days=29)}&end={today}"

        body = client.get(url).json()
        self.assertEqual(body["source"], "db")              # Gold가 없으면 운영 DB
        self.assertIsNone(body["gold"])

        result = self.refresh()
        snap = MartSnapshot.objects.get(id=result["snapshot_id"])
        snap.output_dir = str(self.root / "mart" / Path(snap.output_dir).name)   # 테스트 폴더의 Gold
        snap.save(update_fields=["output_dir"])
        body = client.get(url).json()
        self.assertEqual(body["source"], "gold")
        self.assertEqual(body["gold"]["snapshot_id"], snap.id)
        self.assertEqual(body["today"]["total_count"], 2)
        self.assertEqual(body["today"]["ng_count"], 1)
        self.assertEqual(sum(r["detect_count"] for r in body["defects"]), 1)

        body = client.get(url + "&source=db").json()        # 운영 DB로 강제하면 숫자가 같다 (V8)
        self.assertEqual(body["source"], "db")
        self.assertEqual(body["today"]["total_count"], 2)
