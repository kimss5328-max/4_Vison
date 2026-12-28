#!/usr/bin/env bash
# [내 PC] CI가 만든 배포 파일을 EC2로 보내고 update.sh를 실행한다 (14회차 STEP 6-2)
# 사용법: bash deploy/send.sh TAG      (TAG = 커밋SHA-실행번호-시도번호)
set -euo pipefail
cd "$(dirname "$0")/.."

# 접속 정보(KEY, EC2_IP)는 Git 밖에 둔다. EC2 IP가 바뀌면 이 파일만 고친다
source "$HOME/.config/vision14/target"

TAG="${1:?배포할 TAG를 입력하세요}"
[[ "$TAG" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ ]] || { echo "TAG 형식이 아닙니다: $TAG" >&2; exit 1; }

D="$HOME/vision14-releases/$TAG"
[ "$(cat "$D/tag.txt")" = "$TAG" ] || { echo "내려받은 파일의 버전이 다릅니다" >&2; exit 1; }

# BatchMode: 질문이 나오면 기다리지 않고 실패 / StrictHostKeyChecking: 처음 보는 서버면 거부
SSH_OPTIONS=(-o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=10 -i "$KEY")

echo "[전송] EC2로 배포 파일을 보냅니다"
ssh -n "${SSH_OPTIONS[@]}" "ubuntu@$EC2_IP" "mkdir -p ~/vision14/$TAG"
scp "${SSH_OPTIONS[@]}" "$D/image.tar.gz" "$D/ai.env" "$D/tag.txt" ci/probe.py deploy/update.sh \
    "ubuntu@$EC2_IP:vision14/$TAG/"

echo "[배포] EC2에서 update.sh를 실행합니다"
ssh -n "${SSH_OPTIONS[@]}" "ubuntu@$EC2_IP" "bash ~/vision14/$TAG/update.sh $TAG"
