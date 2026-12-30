#!/usr/bin/env bash
# [내 PC에서 실행] CI가 만든 배포 파일을 EC2로 보내고 update.sh를 실행한다.
# 사용법: bash deploy/send.sh TAG
set -euo pipefail
cd "$(dirname "$0")/.."

TAG="${1:?배포할 TAG를 입력하세요}"
[[ "$TAG" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ ]] || { echo "TAG 형식이 다릅니다: $TAG"; exit 1; }

# KEY(키 파일 경로)와 EC2_IP는 저장소 밖의 파일에서 읽는다. 저장소에 적지 않는다.
source "$HOME/.config/vision14/target"
: "${KEY:?target 파일에 KEY가 없습니다}" "${EC2_IP:?target 파일에 EC2_IP가 없습니다}"

RELEASES="$HOME/vision14-releases"
NEED_MB=1500   # 이전 버전을 남긴 채 새 이미지(약 700MB)를 받는 데 필요한 여유
OPT=(-o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=10
     -o ServerAliveInterval=15 -i "$KEY")

ec2() { ssh "${OPT[@]}" "ubuntu@$EC2_IP" "$@"; }

# 파일이 모두 있고 깨지지 않았는지 확인한다. 서버를 건드리기 전에 한다.
check_release() {
  local dir="$RELEASES/$1"
  [[ -s "$dir/ai.env" && "$(cat "$dir/tag.txt" 2>/dev/null)" == "$1" ]] &&
    gzip -t "$dir/image.tar.gz" 2>/dev/null
}

deploy() {   # deploy TAG yes|no
  local dir="$RELEASES/$1"
  ec2 "mkdir -p ~/vision14/$1" </dev/null &&
  scp -q "${OPT[@]}" "$dir/ai.env" "$dir/tag.txt" ci/probe.py deploy/update.sh \
    "ubuntu@$EC2_IP:vision14/$1/" &&
  ec2 "bash ~/vision14/$1/update.sh $1 $2" < "$dir/image.tar.gz"
}

check_release "$TAG" || { echo "배포 파일이 없거나 깨졌습니다: $RELEASES/$TAG"; exit 1; }

FREE_MB=$(ec2 "df --output=avail -m / | tail -1" </dev/null | tr -d ' ')
# 꺼져 있는 컨테이너도 이전 버전으로 본다. 출력 예: kimchi-ai:TAG true
CURRENT=$(ec2 "sudo -n docker inspect -f '{{.Config.Image}} {{.State.Running}}' vision14-ai 2>/dev/null || true" </dev/null)
read -r OLD_IMAGE OLD_RUNNING <<< "$CURRENT" || true
OLD_TAG="${OLD_IMAGE##*:}"
echo "EC2 여유 공간: ${FREE_MB}MB / 현재 버전: ${OLD_TAG:-없음}"

if [[ "$OLD_TAG" == "$TAG" && "$OLD_RUNNING" == true ]]; then
  echo "이미 이 버전이 실행 중입니다."
  exit 0
fi

KEEP_OLD=yes
if (( FREE_MB < NEED_MB )); then
  KEEP_OLD=no
  # 서버의 이전 버전을 지우므로, 실패할 때 되돌릴 파일이 내 PC에 있어야 한다.
  if [[ -n "$OLD_TAG" ]] && ! check_release "$OLD_TAG"; then
    echo "중단: 되돌릴 파일이 내 PC에 없습니다: $RELEASES/$OLD_TAG"
    exit 1
  fi
fi

if deploy "$TAG" "$KEEP_OLD"; then
  echo "EC2 배포 완료: $TAG"
  exit 0
fi

# 실패했는데 서비스도 꺼져 있으면 이전 버전을 다시 보낸다.
if [[ "$KEEP_OLD" == no && -n "$OLD_TAG" ]]; then
  STATE=$(ec2 "sudo -n docker ps --filter name=^vision14-ai\$ --format '{{.Image}}'" </dev/null) || STATE=unknown
  if [[ "$STATE" == unknown ]]; then
    echo "EC2에 연결할 수 없습니다. 직접 확인하세요."
  elif [[ -z "$STATE" ]]; then
    echo "이전 버전을 다시 보냅니다: $OLD_TAG"
    if deploy "$OLD_TAG" no; then echo "이전 버전 복구 완료"; else echo "복구 실패: 직접 확인하세요."; fi
  fi
fi
echo "EC2 배포 실패: $TAG"
exit 1