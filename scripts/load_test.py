"""부하 테스트 — 여러 건을 한꺼번에 보내 쌓이는 모양과 처리 시간을 본다 (12/17)

실행:
    export KIMCHI_TEST_USER=아이디
    export KIMCHI_TEST_PASSWORD=비밀번호
    python scripts/load_test.py <사진폴더> --count 20
    python scripts/load_test.py <사진폴더> --count 5 --pause   # worker-down용

순서: 사진을 먼저 다 올리고 → 검사 요청을 연달아 보내고 → 전부 끝날 때까지 조회.
업로드 시간이 검사 시간에 섞이지 않게 하려고 올리기를 먼저 끝낸다.
"""

import argparse
import statistics
import time

from _common import (
    POLL_INTERVAL, accept, ask, check_ai_mode, check_env, login,
    pick_images, run_tag, save_results, upload, BASE_URL,
)


def poll_all(session, jobs, timeout):
    """모든 job이 끝날 때까지 1초마다 조회. 중간 상태 변화도 기록한다"""
    started = time.perf_counter()
    done = {}
    while len(done) < len(jobs) and time.perf_counter() - started < timeout:
        for job_id in jobs:
            if job_id in done:
                continue
            body = session.get(f"{BASE_URL}/inspector/inspect/{job_id}/", timeout=15).json()
            status = body.get("status")
            if status in ("SUCCESS", "FAILED"):
                done[job_id] = {
                    "status": status,
                    "finished_ms": round((time.perf_counter() - started) * 1000, 1),
                    "decision": body.get("decision"),
                    "error": body.get("error", {}).get("code"),
                    "durations_ms": body.get("durations_ms"),
                }
        if len(done) < len(jobs):
            time.sleep(POLL_INTERVAL)

    for job_id in jobs:                      # 시간 안에 안 끝난 것
        done.setdefault(job_id, {"status": "TIMEOUT", "finished_ms": None})
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="사진 폴더 (저장소 밖)")
    ap.add_argument("--count", type=int, default=20, help="검사 요청 건수 (기본 20)")
    ap.add_argument("--timeout", type=float, default=180.0, help="전체 대기 제한 초 (기본 180)")
    ap.add_argument("--pause", action="store_true",
                    help="요청을 보내기 전에 멈춤 — worker를 끄고 켜는 실험용")
    args = ap.parse_args()

    check_env()
    check_ai_mode()
    session = login()

    tag = run_tag("load")
    images = upload(session, pick_images(args.folder, args.count), tag)

    setup_at = ask("worker를 끄세요:  docker compose stop worker") if args.pause else None

    # 1. 검사 요청을 연달아 보낸다
    print(f"\n검사 요청 {len(images)}건 전송")
    accepted, rows = [], []
    send_started = time.perf_counter()
    for i, image in enumerate(images, start=1):
        code, body, accept_ms = accept(session, image["id"])
        row = {"no": i, "image_id": image["id"], "accept_status": code, "accept_ms": accept_ms}
        if code == 202:
            row["job_id"] = body.get("job_id")
            accepted.append(body["job_id"])
        else:
            row["error"] = body.get("error", {}).get("code")
        rows.append(row)
    send_ms = round((time.perf_counter() - send_started) * 1000, 1)
    print(f"  접수 {len(accepted)}건 / 보낸 데 걸린 시간 {send_ms}ms")

    restore_at = ask("worker를 다시 켜세요:  docker compose start worker") if args.pause else None

    # 2. 전부 끝날 때까지 조회
    print(f"\n{len(accepted)}건이 끝날 때까지 조회 (최대 {args.timeout:.0f}초)")
    finished = poll_all(session, accepted, args.timeout)
    for row in rows:
        row.update(finished.get(row.get("job_id"), {}))

    # 3. 건별 표
    print("\n" + "=" * 72)
    print(f"{'#':>3}  {'접수':>6} {'접수ms':>7}  {'결과':<8} {'완료ms':>8}  판정/오류")
    print("-" * 72)
    for r in rows:
        mark = r.get("decision") or r.get("error") or ""
        fin = r.get("finished_ms")
        print(f"{r['no']:>3}  {r['accept_status']:>6} {r['accept_ms']:>7.1f}  "
              f"{str(r.get('status') or '-'):<8} {fin if fin is not None else '-':>8}  {mark}")
    print("=" * 72)

    # 4. 요약
    ok = [r for r in rows if r.get("status") == "SUCCESS"]
    fail = [r for r in rows if r.get("status") == "FAILED"]
    accept_times = [r["accept_ms"] for r in rows]
    finish_times = [r["finished_ms"] for r in ok if r.get("finished_ms") is not None]

    summary = {
        "요청": len(rows),
        "접수(202)": len(accepted),
        "SUCCESS": len(ok),
        "FAILED": len(fail),
        "TIMEOUT": sum(1 for r in rows if r.get("status") == "TIMEOUT"),
        "접수 응답 평균ms": round(statistics.mean(accept_times), 1) if accept_times else None,
        "접수 응답 최대ms": round(max(accept_times), 1) if accept_times else None,
        "완료 평균ms": round(statistics.mean(finish_times), 1) if finish_times else None,
        "완료 최대ms": round(max(finish_times), 1) if finish_times else None,
    }
    for k, v in summary.items():
        print(f"  {k}: {v}")

    save_results(f"load_{len(rows)}", {
        "run_tag": tag, "count": args.count, "send_ms": send_ms,
        "setup_at": setup_at, "restore_at": restore_at,
        "summary": summary, "rows": rows,
    })


if __name__ == "__main__":
    main()
