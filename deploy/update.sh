#!/usr/bin/env bash
# [EC2] 새 이미지로 AI 서버를 교체한다. 검사에 실패하면 이전 컨테이너로 되돌린다 (14회차 STEP 6-2)
# send.sh가 SSH로 실행한다. 직접 실행할 때: bash update.sh TAG
set -euo pipefail

NAME=vision14-ai
PREV=vision14-previous
IMAGE=ai-lab-ai
MODE=dummy      # 모델(NDA)을 EC2에 올리기 전까지는 dummy. 모델을 연결하면 yolo로 바꾼다

TAG="${1:?배포할 TAG를 입력하세요}"
[[ "$TAG" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ ]] || { echo "TAG 형식이 아닙니다: $TAG" >&2; exit 1; }

# 배포 두 개가 동시에 실행되지 않게 잠근다
cd "$HOME/vision14"
exec 9>update.lock
flock -n 9 || { echo "다른 배포가 진행 중입니다" >&2; exit 1; }

cd "$TAG"
[ "$(cat tag.txt)" = "$TAG" ] || { echo "파일의 버전이 다릅니다" >&2; exit 1; }
test -s ai.env
test -s probe.py

echo "[1/4] 이미지 등록"      # 여기서 실패해도 기존 서버는 그대로 돌고 있다
sudo -n docker load -i image.tar.gz
sudo -n docker image inspect "$IMAGE:$TAG" >/dev/null

echo "[2/4] 기존 컨테이너를 백업 이름으로 변경"
OLD_ID=$(sudo -n docker inspect -f '{{.Id}}' "$NAME" 2>/dev/null || true)   # 첫 배포면 비어 있다
if sudo -n docker inspect "$PREV" >/dev/null 2>&1; then
    sudo -n docker rm "$PREV"      # 실행 중이면 오류를 내고 멈춘다 (강제로 지우지 않는다)
fi
if [ -n "$OLD_ID" ]; then
    sudo -n docker rename "$OLD_ID" "$PREV"
fi

rollback() {
    echo "[실패] 새 버전 로그:"
    sudo -n docker logs --tail 30 "$NAME" || true
    sudo -n docker rm -f "$NAME" || true
    if [ -n "$OLD_ID" ]; then
        sudo -n docker rename "$OLD_ID" "$NAME"
        sudo -n docker start "$OLD_ID"
        echo "[복구] 이전 버전으로 되돌렸습니다"
    fi
    exit 1
}

echo "[3/4] 새 컨테이너로 교체"   # 메모리가 작아서 두 개를 같이 띄우지 않는다 (잠깐 끊김)
if [ -n "$OLD_ID" ]; then
    sudo -n docker stop "$OLD_ID" || rollback
fi
sudo -n docker run -d --name "$NAME" --restart unless-stopped \
    --env-file ai.env --log-opt max-size=5m --log-opt max-file=2 \
    -p 127.0.0.1:8001:8001 "$IMAGE:$TAG" || rollback

echo "[4/4] API 검사 (mode=$MODE)"
python3 probe.py 8001 --mode "$MODE" || rollback

echo "$TAG" > "$HOME/vision14/current"
rm -f image.tar.gz
# 디스크 정리: 지금 버전과 바로 전 버전만 남긴다 (이미지 1개가 약 2.6GB)
sudo -n docker image ls "$IMAGE" --format '{{.Repository}}:{{.Tag}}' | while read -r img; do
    [ "$img" = "$IMAGE:$TAG" ] && continue
    sudo -n docker image rm "$img" >/dev/null 2>&1 || true   # 백업 컨테이너가 쓰는 이미지는 지워지지 않고 남는다
done
echo "배포 성공: $TAG"
