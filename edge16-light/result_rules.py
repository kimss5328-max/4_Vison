"""Django 검사 한 건을 신호등 상태와 설명으로 변환한다. (16-02 부록 A 기준)"""
import math


def classify(job):
    status = job["status"]
    if status in ("PENDING", "RUNNING"):
        return "RUNNING", "검사 결과를 기다리고 있습니다."
    if status in ("FAILURE", "FAILED"):   # (12/30) 우리 프로젝트는 FAILED를 쓴다
        return "ERROR", "검사 실패 · Worker와 Jetson 로그를 확인하세요."
    if status != "SUCCESS":
        raise ValueError("알 수 없는 작업 상태")

    # 모의 촬영에는 제품 판정 표시를 하지 않는다.
    label = str(job.get("label") or "").strip()
    if label.startswith("DEMO:") or job.get("demo") is True:
        return "UNKNOWN", "모의 촬영 · 제품 판정을 보류합니다."

    # 팀에서 최종 판정값을 제공하면 그 값을 우선한다. (우리 프로젝트: decision = OK·NG·UNKNOWN)
    if "decision" in job:
        verdict = job["decision"]
    else:
        sample = job.get("sample")
        if label == "UNKNOWN":
            return "UNKNOWN", "판정 근거가 부족합니다."
        if sample in ("rocket", "astronaut"):
            score = job.get("confidence")
            if (not label or type(score) not in (int, float)
                    or not math.isfinite(score) or not 0 <= score <= 1):
                raise ValueError("분류 결과 또는 신뢰도 확인")
            if label == "space shuttle":
                return "OK", "분류 실습 · 기대 라벨 일치"
            return "NG", "분류 실습 · 기대 라벨 불일치"
        verdict = label

    if verdict == "OK":
        return "OK", "제품 판정 · 정상"
    if verdict == "NG":
        return "NG", "제품 판정 · 이물 검출"
    if verdict in ("UNKNOWN", None, ""):
        return "UNKNOWN", "판정 보류 · 최종 판정값을 확인하세요."
    raise ValueError("제품 판정값 확인")
