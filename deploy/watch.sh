#!/usr/bin/env bash
# [내 PC] 30초마다 CI 결과를 보고, 성공한 새 이미지를 EC2에 자동 배포한다 (14회차 STEP 6-2)
# 실행: bash deploy/watch.sh      종료: Ctrl+C
# 저장소가 공개라서 내 PC를 GitHub Runner로 등록하지 않고 이 방식을 쓴다.
set -euo pipefail
cd "$(dirname "$0")/.."

REPO=kimss5328-max/4_Vison
BRANCH=feature/ci-ai
WORKFLOW=.github/workflows/ai-ci.yml

# 가장 최근 push의 CI 정보: 실행번호 시도번호 커밋 상태 결과
latest_ci() {
    gh api "repos/$REPO/actions/runs?branch=$BRANCH&event=push&per_page=10" \
        --jq "[.workflow_runs[] | select(.path | startswith(\"$WORKFLOW\"))][0] | [.id, .run_attempt, .head_sha, .status, (.conclusion // \"-\")] | @tsv"
}

read -r ID ATTEMPT SHA STATUS CONCLUSION <<< "$(latest_ci)"
[ -n "${ID:-}" ] || { echo "CI 실행 기록을 읽지 못했습니다 (gh auth status 확인)" >&2; exit 1; }
# 시작할 때 이미 끝난 실행은 건너뛴다. 진행 중이면 끝난 뒤 배포한다
SEEN=""
[ "$STATUS" = completed ] && SEEN="$ID-$ATTEMPT"

echo "자동 배포 감시 시작: $REPO ($BRANCH)"
echo "다음 push부터 자동 배포합니다. 종료: Ctrl+C"

while sleep "${INTERVAL:-30}"; do
    INFO=$(latest_ci) || { echo "$(date +%T) GitHub 조회 실패. 다시 시도합니다"; continue; }
    read -r ID ATTEMPT SHA STATUS CONCLUSION <<< "$INFO"
    [ "$STATUS" = completed ] || continue
    [ "$ID-$ATTEMPT" != "$SEEN" ] || continue
    SEEN="$ID-$ATTEMPT"

    if [ "$CONCLUSION" != success ]; then
        echo "$(date +%T) CI 결과 $CONCLUSION: 배포하지 않습니다 (기존 서버 유지)"
        continue
    fi

    TAG="$SHA-$ID-$ATTEMPT"
    D="$HOME/vision14-releases/$TAG"
    echo "$(date +%T) CI 성공. 배포 시작: $TAG"
    rm -rf "$D"      # 전에 받다가 만 파일이 있으면 지우고 새로 받는다
    if gh run download "$ID" --repo "$REPO" --name "ai-$TAG" --dir "$D" && bash deploy/send.sh "$TAG"; then
        echo "$(date +%T) 자동 배포 완료: $TAG"
        rm -f "$D/image.tar.gz"
    else
        echo "$(date +%T) 자동 배포 실패: 위 오류를 확인하세요. 감시는 계속합니다"
    fi
done
