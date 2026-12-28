#!/usr/bin/env bash
# 내 PC에서 실행된다. GitHub Actions의 CI 성공을 감시하다가 자동으로 EC2에 배포한다.

# 오류 발생 시 실행 중단
set -euo pipefail

# 프로젝트 최상위 폴더로 이동
cd "$(dirname "$0")/.."

# 감시할 브랜치 (팀 공용 브랜치로 옮기면 main으로 바꾼다)
BRANCH="${BRANCH:-feature/train}"

# 현재 GitHub 저장소 정보 가져오기
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)

# 가장 최근 CI 실행 정보를 조회하는 함수
latest_ci() {
    gh api "repos/$REPO/actions/workflows/ai-ci.yml/runs?branch=$BRANCH&event=push&per_page=1" \
        --jq '.workflow_runs[0] | [.id, .run_attempt, .head_sha, .status, (.conclusion // "-")] | @tsv'
}

# 기존 CI 실행 기록을 저장하여 중복 배포 방지
read -r ID ATTEMPT SHA STATUS CONCLUSION <<< "$(latest_ci)"
SEEN="$ID-$ATTEMPT"

echo "=============================="
echo "CI/CD 자동 배포 감시 시작"
echo "저장소: $REPO"
echo "브랜치: $BRANCH"
echo "다음 Push부터 자동 배포합니다."
echo "종료하려면 Ctrl+C"
echo "=============================="

# 30초마다 GitHub Actions 실행 결과 확인
while sleep 30; do

    read -r ID ATTEMPT SHA STATUS CONCLUSION <<< "$(latest_ci)"

    # CI 실행이 끝나지 않았으면 대기
    [[ "$STATUS" == "completed" ]] || continue

    # 이미 확인한 실행이면 건너뛰기
    [[ "$ID-$ATTEMPT" != "$SEEN" ]] || continue

    SEEN="$ID-$ATTEMPT"

    # CI가 실패하면 배포하지 않음
    if [[ "$CONCLUSION" != "success" ]]; then
        echo "CI 실패: 자동 배포 중단"
        continue
    fi

    # 최신 커밋인지 확인
    LATEST_SHA=$(gh api "repos/$REPO/commits/$BRANCH" --jq .sha)

    if [[ "$SHA" != "$LATEST_SHA" ]]; then
        echo "이전 버전 배포 생략"
        continue
    fi

    # CI에서 생성한 Docker 이미지 태그 구성
    TAG="$SHA-$ID-$ATTEMPT"

    # Artifact 다운로드 폴더 생성
    D="$HOME/vision14-releases/$TAG"
    mkdir -p "$D"

    echo "CI 성공: $TAG"
    echo "Artifact 다운로드 시작"

    # CI에서 검증한 Docker 이미지 다운로드
    gh run download "$ID" \
        --repo "$REPO" \
        --name "ai-$TAG" \
        --dir "$D"

    # 기존 배포 스크립트를 실행하여 EC2에 자동 배포
    bash deploy/send.sh "$TAG"

    echo "CD 자동 배포 완료: $TAG"
done
