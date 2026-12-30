#!/usr/bin/env bash
# [내 PC에서 실행] CI 성공을 30초마다 확인하고, 새 버전이 나오면 EC2에 배포한다.
# 사용법: bash deploy/watch.sh [브랜치]   기본값 feature/PM. 종료는 Ctrl+C
set -euo pipefail
cd "$(dirname "$0")/.."

BRANCH="${1:-feature/PM}"
INTERVAL="${INTERVAL:-30}"
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)

latest_ci() {
  gh api -X GET "repos/$REPO/actions/workflows/ai-ci.yml/runs" \
    -f branch="$BRANCH" -f event=push -F per_page=1 \
    --jq '.workflow_runs[0] // empty | [.id, .run_attempt, .head_sha, .status, (.conclusion // "-")] | @tsv'
}

# 이미 끝난 실행은 다시 배포하지 않는다. 진행 중인 실행은 끝나면 배포한다.
SEEN=""
FIRST=$(latest_ci)
read -r ID ATTEMPT SHA STATUS CONCLUSION <<< "$FIRST" || true
if [[ "${STATUS:-}" == completed ]]; then SEEN="$ID-$ATTEMPT"; fi

echo "자동 배포 감시 시작: $REPO ($BRANCH)"
echo "다음 push부터 배포합니다. 종료하려면 Ctrl+C"

while sleep "$INTERVAL"; do
  # 인터넷이 잠깐 끊겨도 감시를 멈추지 않는다.
  LINE=$(latest_ci) || { echo "GitHub 조회 실패. 다시 시도합니다."; continue; }
  [[ -n "$LINE" ]] || continue
  read -r ID ATTEMPT SHA STATUS CONCLUSION <<< "$LINE"
  [[ "$STATUS" == completed && "$ID-$ATTEMPT" != "$SEEN" ]] || continue
  SEEN="$ID-$ATTEMPT"

  if [[ "$CONCLUSION" != success ]]; then
    echo "$(date +%T) CI 결과가 $CONCLUSION 이라 배포하지 않습니다."
    continue
  fi

  TAG="$SHA-$ID-$ATTEMPT"
  D="$HOME/vision14-releases/$TAG"
  echo "$(date +%T) CI 성공: $TAG"
  if [[ ! -s "$D/image.tar.gz" ]]; then
    echo "Artifact 내려받는 중"
    rm -rf "$D.part"
    if ! gh run download "$ID" --repo "$REPO" --name "ai-$TAG" --dir "$D.part"; then
      echo "내려받기 실패. 직접 배포하세요."
      continue
    fi
    rm -rf "$D"
    mv "$D.part" "$D"
  fi

  if bash deploy/send.sh "$TAG"; then
    echo "$(date +%T) CD 자동 배포 완료: $TAG"
  else
    echo "$(date +%T) CD 실패: $TAG (감시는 계속합니다)"
  fi
done