#!/usr/bin/env bash
# [EC2에서 실행] 새 이미지를 등록하고 FastAPI 컨테이너를 교체한다. send.sh가 호출한다.
# 이미지(image.tar.gz)는 파일로 저장하지 않고 표준입력으로 받는다. 디스크를 아끼기 위해서다.
set -euo pipefail

TAG="${1:?배포할 TAG를 입력하세요}"
KEEP_OLD="${2:?yes 또는 no}"   # yes: 이전 버전을 남긴다 / no: 디스크가 부족해 먼저 지운다
[[ "$TAG" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ ]]

IMAGE=kimchi-ai
NAME=vision14-ai
PREV=vision14-previous
BASE="$HOME/vision14"
MODEL_DIR="$BASE/models"
MODEL_FILE=kimchi_yolo_v4_1s.onnx

d() { sudo -n docker "$@"; }
exists() { d inspect "$1" >/dev/null 2>&1 </dev/null; }

# 컨테이너와 그 이미지를 함께 지운다.
remove_with_image() {
  local img
  img=$(d inspect -f '{{.Image}}' "$1" </dev/null)
  d rm -f "$1" >/dev/null </dev/null
  d rmi -f "$img" >/dev/null 2>&1 </dev/null || true
}

# 두 배포가 동시에 실행되지 않게 잠근다.
exec 9>"$BASE/update.lock"
flock -n 9 || { echo "다른 배포가 진행 중입니다."; exit 1; }

cd "$BASE/$TAG"
test "$(cat tag.txt)" = "$TAG"
test -s ai.env
test -s probe.py

# 두 버전 전의 컨테이너를 정리한다.
if exists "$NAME" && exists "$PREV"; then remove_with_image "$PREV"; fi

if [[ "$KEEP_OLD" == no ]] && exists "$NAME"; then
  echo "[1/3] 디스크가 부족해 이전 버전을 먼저 지웁니다 (서비스 잠시 중단)"
  remove_with_image "$NAME"
fi

echo "[2/3] 새 이미지 등록"
gunzip -c | d load
d image inspect "$IMAGE:$TAG" >/dev/null </dev/null

echo "[3/3] 컨테이너 교체와 검사"
if exists "$NAME"; then
  d stop "$NAME" >/dev/null </dev/null
  d rename "$NAME" "$PREV" </dev/null
fi

# 서버에 모델 파일이 있을 때만 연결하고 yolo 모드로 검사한다.
MODE=dummy
MOUNT=()
if [[ -s "$MODEL_DIR/$MODEL_FILE" ]]; then
  MODE=yolo
  MOUNT=(-v "$MODEL_DIR:/models:ro")
fi
echo "검사 모드: $MODE"

if d run -d --name "$NAME" --restart unless-stopped \
     --env-file ai.env ${MOUNT[@]+"${MOUNT[@]}"} \
     --log-opt max-size=5m --log-opt max-file=2 \
     -p 127.0.0.1:8001:8001 "$IMAGE:$TAG" </dev/null &&
   python3 probe.py 8001 --mode "$MODE" </dev/null
then
  echo "$TAG" > "$BASE/current"
  echo "배포 성공: $TAG"
  exit 0
fi

echo "배포 실패: 새 컨테이너 로그"
d logs --tail 30 "$NAME" </dev/null || true
if exists "$NAME"; then remove_with_image "$NAME"; fi
if exists "$PREV"; then
  d rename "$PREV" "$NAME" </dev/null
  d start "$NAME" >/dev/null </dev/null
  echo "이전 버전으로 복구했습니다."
fi
exit 1