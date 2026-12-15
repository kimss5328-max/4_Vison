"""
kimchi 테스트 — 이미지 목록 페이지네이션 (API-03, 12/10)

실행: python manage.py test kimchi
- 테스트용 DB를 새로 만들어 migration 0001~0011을 적용한 뒤 실행하고, 끝나면 지운다 (내 db.sqlite3는 건드리지 않음)
- 이미지 파일은 만들지 않고 DB 줄만 넣는다 (목록 API는 파일을 읽지 않음)
"""

import tempfile   # 업로드 테스트용 임시 media 폴더 (12/15)
import uuid

from django.core.files.uploadedfile import SimpleUploadedFile   # (12/15)
from django.db import connection
from django.test import TestCase, override_settings   # override_settings 추가 (12/15)
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from .models import AIModel, InferenceEvent, InspectionJob, UploadedImage, User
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