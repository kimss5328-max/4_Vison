#!/usr/bin/env bash
# 내 PC에서 실행된다. STEP 5-2에서 직접 실행했던 SSH·SCP 명령어를 자동화한 파일이다.

# 명령어 실행 중 오류가 발생하면 중단
set -euo pipefail

# 프로젝트 최상위 폴더로 이동
cd "$(dirname "$0")/.."

# 기존 EC2 접속 정보 불러오기 (KEY, EC2_IP)
source "$HOME/.config/vision14/target"

# GitHub CI에서 생성한 이미지 태그 전달받기
TAG="${1:?배포할 TAG를 입력하세요}"

# 이미지 태그 형식 확인
[[ "$TAG" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ ]]

# 다운로드한 Artifact 저장 위치
D="$HOME/vision14-releases/$TAG"

# 다운로드한 파일의 버전이 일치하는지 확인
test "$(cat "$D/tag.txt")" = "$TAG"

# SSH 접속 옵션 설정
SSH_OPTIONS=(
    -o StrictHostKeyChecking=yes
    -o BatchMode=yes
    -o ConnectTimeout=10
    -i "$KEY"
)

# EC2에 새로운 배포 버전 폴더 생성
ssh "${SSH_OPTIONS[@]}" ubuntu@"$EC2_IP" \
    "mkdir -p ~/vision14/$TAG"

# Docker 이미지, 환경설정, 테스트 및 배포 스크립트 전송
scp "${SSH_OPTIONS[@]}" \
    "$D/image.tar.gz" \
    "$D/ai.env" \
    "$D/tag.txt" \
    ci/probe.py \
    deploy/update.sh \
    "ubuntu@$EC2_IP:vision14/$TAG/"

# EC2에 접속하여 update.sh 실행
ssh "${SSH_OPTIONS[@]}" ubuntu@"$EC2_IP" \
    "bash ~/vision14/$TAG/update.sh $TAG"
