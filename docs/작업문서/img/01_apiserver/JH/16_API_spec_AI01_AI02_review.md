# 16. 08 API 명세서 v0.5.1 — AI-01·AI-02 대조 결과 (수정할 곳)

- 검토: 김주한 (AI SERVER) · 2026-12-08 · 받는 사람: 권지현
- 대조 기준: 실제 코드 `ai_service/main.py`(`feature/ai-service` 85eeb5b, 명세서가 본 f366b86과 코드 동일), 김도은 `handoff_v4_1`(12/8 14시), 18번 FastAPI 단독 실행 결과
- 결론: **AI-01·AI-02 구조와 필드는 코드와 같다 ✅.** 아래 6곳만 고치면 된다 (1~3은 값이 다름, 4~6은 보완).

## 1. 고칠 곳

| No | 위치 | 지금 (v0.5.1) | 고칠 내용 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | 0절 판정 기준, 5절 API-04, 7절 추론 설정, 8절 체크리스트 7 | 병해·갈변 **0.20** | v4_1 전달 기준은 병해·갈변 **0.30** (나머지 0.5). 어느 값으로 할지 15번 결정 후 반영. 근거 문서: `handoff_v4_1/README.txt` (v4 val 100장, 병해 F1 .400) | 김도은 12/8 전달. 0.20은 12/7 `postprocess_v4.csv` 기준 (v4_1 이전 결과) |
| 2 | 7절 가중치 | `models/final/final_best.pt` | 서비스 후보: `kimchi_v4_1_best.pt` (baseline_v4_1, sha256 `c32da1cc8ecf…`). 경로는 `KIMCHI_MODEL_PATH`로 지정 또는 기본 경로에 복사. **어느 모델을 쓸지는 15번 결정** → 확정 전까지 "🟡 v4_1 추천(김도은), 팀 확정 전" | handoff README 1 |
| 3 | 8절 "코드에서 확인·수정할 것" 실제 추론 시간 | PC2에서 **CPU** 1920 실측 | 김주한 PC **GPU**(RTX 3060) 실측 완료: **13.0~13.2 ms** (첫 요청 46.3 ms). CPU 참고값 465~749 ms | 팀이 GPU 사용으로 정함. 18번 결과 |
| 4 | 7절 AI-01 응답 예시 `image_size` | 1920 × 1080 | 4848 × 2704 (실제 촬영 원본 크기). `IMGSZ 1920`은 모델 입력 크기라서 응답의 `image_size`와 다르다는 한 줄 추가 | 18번 실제 응답 |
| 5 | 7절 AI-01 오류 | 400 `FILE_REQUIRED`, 400 `NOT_IMAGE`만 있음 | 아래 2절 표로 보완 (422·405·500 추가) | `main.py`·FastAPI 기본 동작 |
| 6 | 7절 모델 키 | `kimchi_yolo_v1` | 그대로 두되 "모델을 v4_1로 바꿔도 키를 유지할지 15번 결정 🟡" 한 줄 추가. 바꾸면 `main.py` `MODEL_KEY`와 AIModel 시드를 **같이** 바꿔야 함 | handoff README 3 |

## 2. AI-01 오류 표 (7절에 넣을 내용)

| 상황 | FastAPI 응답 | Django가 받았을 때 |
| --- | --- | --- |
| 빈 파일 (0 byte) | 400 `FILE_REQUIRED` | 502 `AI_BAD_RESPONSE` |
| 이미지로 읽을 수 없음 | 400 `NOT_IMAGE` | 502 `AI_BAD_RESPONSE` |
| `file` 필드 자체가 없음 | 422 (FastAPI 기본 형식 `{"detail":[…]}`) | 502 (Django는 항상 `file`을 보내므로 실제로는 안 생김) |
| GET으로 호출 | 405 | — |
| 추론 중 예외 | 500 | 502 `AI_BAD_RESPONSE` |
| 5초 안에 응답 없음 | — | 504 `AI_TIMEOUT` |
| 서버 꺼짐 | — | 503 `AI_SERVER_DOWN` |

- Django 쪽 코드명은 `ai_gateway/services.py`와 5절 공통 오류 표에 있는 이름과 같다 ✅
- 확장자 제한(jpg·jpeg·png·bmp)은 **Django 업로드(API-02)에서만** 한다. FastAPI는 확장자를 보지 않고 실제로 열리는지(`cv2.imdecode`)만 본다.

## 3. 참고

- 판정 기준·`model_key`·UNKNOWN 문구처럼 팀이 정해야 하는 것은 `18_FastAPI_test_report.md` 4절 발견 사항에 있다. 15번에서 결정되면 0절·5절·7절에 반영하면 된다.
