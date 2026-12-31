# 16회차 PC와 Jetson 추론 결과 비교 (권지현)

- 작성일: 2026-12-30
- 작성자: 권지현 (Frontend·Docs)
- TODO: 99번 ② 배포 전 기록, 98번 ⑥ 연결 확인, 77~79번 ⑦~⑨ worker 연결·검사
- 참고: 16_01 STEP 6-2, 김성섭 `16_Jetson_배포기록`

## 1. 무엇을 확인했나

같은 사진을 내 PC의 AI 서버와 팀 공용 Jetson의 AI 서버에 보냈어요. 두 서버의 검사 결과와 추론 시간을 비교했어요.

- 같은 사진이면 검출 결과가 같아야 해요. 그래야 Jetson으로 옮겨도 판정이 바뀌지 않아요.
- 추론 시간이 얼마나 차이 나는지 기록해요. 이 값은 나중에 대기 시간(100번)과 알림 기준을 정할 때 써요.

## 2. 비교 환경

| 항목 | 내 PC | Jetson |
|---|---|---|
| 주소 | localhost:8001 | `<JETSON_IP>`:8001 |
| 실행 방식 | docker compose의 fastapi (기존 버전) | 컨테이너 team-edge-ai (이미지 team-edge-ai:onnx) |
| 모델 형식 | PyTorch (.pt) | ONNX (.onnx) |
| 모델 이름 | kimchi_yolo_v4_1s | kimchi_yolo_v4_1s |
| 장치 | CPU | CPU |
| /health 결과 | status ok, mode yolo, device CPU | status ok, mode yolo, device CPU |

두 서버 모두 CPU로 추론했어요. 그래서 이번 비교는 "PC CPU(PyTorch)와 Jetson CPU(ONNX)"의 비교예요.

## 3. 측정 방법

1. 두 서버의 /health로 살아 있는지 확인했어요.
2. 데우기: 서버마다 정상 사진을 한 번 보내고 결과는 버렸어요. 첫 추론은 모델 준비 때문에 느려서 빼요.
3. 사진 2장을 서버마다 3번씩 보냈어요. 모두 12번이에요.
4. 요청마다 X-Job-Id에 이름표를 붙였어요. 예: cmp-jetson-ng_img1-1
5. 응답 JSON에서 검출 개수, 라벨 종류, inference_ms(모델 추론 시간)를 비교했어요.

사용한 사진

| 사진 | 종류 | 위치 |
|---|---|---|
| ng_img1.jpg | 이물 사진 | ai_service/samples/ |
| ok_img1.png | 정상 사진 | ai_service/samples/ |

사진과 결과 JSON은 Git에 올리지 않아요(.gitignore의 *.jpg, *.png, scripts/results/).

## 4. 결과

### 4-1. 회차별 결과

| 서버 | 사진 | 회차 | 검출 | 추론 시간 |
|---|---|---|---|---|
| PC | 이물 | 1 | 6개 | 165.6ms |
| PC | 이물 | 2 | 6개 | 123.3ms |
| PC | 이물 | 3 | 6개 | 131.0ms |
| PC | 정상 | 1 | 0개 | 112.2ms |
| PC | 정상 | 2 | 0개 | 108.2ms |
| PC | 정상 | 3 | 0개 | 103.5ms |
| Jetson | 이물 | 1 | 6개 | 695.6ms |
| Jetson | 이물 | 2 | 6개 | 699.1ms |
| Jetson | 이물 | 3 | 6개 | 703.2ms |
| Jetson | 정상 | 1 | 0개 | 552.5ms |
| Jetson | 정상 | 2 | 0개 | 546.5ms |
| Jetson | 정상 | 3 | 0개 | 552.2ms |

이물 사진에서 찾은 라벨 4종은 PC와 Jetson이 같았어요: 나뭇가지류, 나뭇잎·종이류, 병해·갈변, 플라스틱·돌·금속류.

### 4-2. 요약

| 사진 | PC 평균 | Jetson 평균 | 배수 | 검출 일치 |
|---|---|---|---|---|
| 이물 | 140.0ms | 699.3ms | 약 5.0배 | 6개 = 6개 |
| 정상 | 108.0ms | 550.4ms | 약 5.1배 | 0개 = 0개 |

## 5. 해석

- **정확도: 같아요.** 이물 사진은 두 서버 모두 6개를 찾았고 라벨 종류도 같아요. 정상 사진은 두 서버 모두 0개예요. Jetson으로 옮겨도 판정은 바뀌지 않을 것으로 봐요.
- **속도: Jetson이 약 5배 느려요.** 김성섭 님 결과(PC 141~151ms, Jetson 710~770ms)와 거의 같아요.
- **안정성: 좋아요.** Jetson은 3번 반복해도 차이가 10ms 안쪽이에요. PC 첫 회(165.6ms)만 조금 튀었어요.
- **대기 시간:** Jetson 추론은 약 0.7초예요. 지금 AI 대기 시간(5초) 안에 충분히 들어와요. 다만 여러 명이 동시에 보내면 줄을 서서 더 길어질 수 있어요(100번에서 확인).

## 6. 김성섭 님 결과와 비교

| 항목 | 김성섭 | 권지현 |
|---|---|---|
| PC 모델 형식 | ONNX | PyTorch |
| 이물 검출 | 6개 일치 | 6개 일치 |
| 정상 검출 | 0개 일치 | 0개 일치 |
| PC 추론 | 141~151ms | 103.5~165.6ms |
| Jetson 추론 | 710~770ms | 546.5~703.2ms |

내 PC는 PyTorch, 성섭 님 PC는 ONNX로 비교했어요. 형식이 달라도 검출 결과는 같았어요.

## 7. Jetson 연동 검사 (TODO 77~79번)

### 7-1. 무엇을 했나

내 PC Kubernetes(minikube `kimchi-k8s`)의 worker가 AI 요청을 PC 안의 fastapi 대신 Jetson으로 보내게 바꿨어요. 방법은 김성섭 님 문서 2-4절과 같아요. 코드는 고치지 않았고 worker의 AI_SERVICE_URL만 바꿨어요.

- 바꾼 뒤 worker 안의 주소: `http://<JETSON_IP>:8001`
- worker 안에서 Jetson /health: status ok, mode yolo, device CPU
- 되돌리기: worker의 AI_SERVICE_URL 설정을 지우면 원래 주소(http://fastapi:8001)로 돌아가요.

### 7-2. 검사 화면 버튼으로 검사한 결과 (권지현)

| 항목 | 이물 사진 | 정상 사진 |
|---|---|---|
| 사진 | ng_img1_jetson1230.jpg | ok_img1_jetson1230.png |
| job_id | 13c6f960-f4a2-4170-a484-c29f73ff36a3 | (DB에서 확인) |
| 상태 | SUCCESS | SUCCESS |
| 판정 | NG, 검출 6개 | OK, 검출 0개 |
| 추론 시간 (inference) | 700.3ms | - |
| AI 왕복 (ai_http) | 1046.1ms | - |
| 전체 (total) | 1059.8ms | 화면 표시 1.1초 |

이물 사진은 같은 job_id를 세 곳에서 확인했어요.

| 확인한 곳 | 결과 |
|---|---|
| worker 로그 | task_start → ai_done(ai_http 1046.1ms, inference 700.3ms) → task_success(NG, 6개) |
| DB | 판정 NG, 검출 6개 |
| PC fastapi 로그 | 0줄. PC 안의 AI 서버는 이 검사를 처리하지 않았어요 |

추론 시간 700.3ms는 4절의 Jetson 평균(699.3ms)과 거의 같고, PC(140.0ms)와는 달라요. 그래서 Jetson이 추론한 것으로 판단해요.

### 7-3. 팀원 결과

| 팀원 | 결과 |
|---|---|
| 김성섭 | 완료. smoke_test로 정상 OK, 이물 NG(6개). 같은 ID를 worker·Jetson·DB에서 확인(김성섭 문서 2-6). 화면 버튼으로 정상 사진(T01) 검사: job a5d67774-d429-4f93-a305-7d733c7851ca, OK, 검출 0개, total 1014.8ms, 화면 표시 2.1초 |
| 이동윤 | 완료. Jetson. 정상 OK(0개, job 896d6a66-…, total 1078.5ms), 이물 NG(5개, job 9d400702-…, total 1032.2ms) |
| 김도은 | 완료. Jetson. 이물 NG(17개, total 894.4ms), 이물 NG(3개, total 937.3ms) (12/31 다시 확인). 12/30에는 자기 Raspberry Pi에 같은 ONNX 서버를 올려서도 시험: 정상 OK(0개, 3079.1ms), 이물 NG(17개, 3000.0ms), Pi 추론 2.7초 |
| 김주한 | 12/30 결석 |

### 7-4. 그림

| 16_jetson_01_jihyun_ok.png | 16_jetson_02_seongseop_ok.png | 16_jetson_03_model_file.png |
|---|---|---|
| ![](../최종산출물/img/16_jetson_01_jihyun_ok.png) | ![](../최종산출물/img/16_jetson_02_seongseop_ok.png) | ![](../최종산출물/img/16_jetson_03_model_file.png) |
| 권지현 PC: minikube 상태, worker 주소, Jetson /health, 정상 사진 OK | 김성섭 PC: worker 주소, task_success 로그(OK, 검출 0개), 화면 OK | Jetson: ~/edge16-team/models/kimchi_yolo_v4_1s.onnx (11MB) |

| 16_jetson_04_doeun_ok_ng.png | 16_jetson_05_dongyun_ok_ng.png | |
|---|---|---|
| ![](../최종산출물/img/16_jetson_04_doeun_ok_ng.png) | ![](../최종산출물/img/16_jetson_05_dongyun_ok_ng.png) | |
| 김도은 PC: Jetson, NG 17개·NG 3개 (12/31) | 이동윤 PC: Jetson, OK 0개·NG 5개 | |

그림 01·02·04·05는 김치 사진 칸을 가리고, Jetson IP를 `<JETSON_IP>`로 가렸어요.

### 7-5. 알게 된 점

- **이미 검사한 사진은 Jetson에 가지 않아요.** Django가 저장된 결과를 바로 돌려줘요(already_inspected). 연동을 시험할 때는 파일 이름을 바꾼 복사본을 새로 올려서 검사해요.
- **job_id는 DB에서 최근 검사를 조회해서 찾는 게 가장 쉬워요.** 검사 화면에는 job_id가 따로 보이지 않아요.
- **Jetson은 Wi-Fi라 가끔 연결이 잠깐 끊겨요.** 시간 초과가 나면 한두 번 다시 확인해요.
- minikube 연결 이름(context)이 없다고 나오면 minikube를 먼저 켜요.

## 8. 남은 일

- 같은 job_id의 Jetson 로그 확인(김성섭 님께 job_id 전달, 105번)
- 11번 보고서(83번)와 연결도(104번)에 이 결과 반영하기
