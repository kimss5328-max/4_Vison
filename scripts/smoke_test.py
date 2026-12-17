"""기본 동작 확인 — 조건마다 1건씩 보내 기대 결과와 맞는지 본다 (12/17)

실행:
    export KIMCHI_TEST_USER=아이디
    export KIMCHI_TEST_PASSWORD=비밀번호
    python scripts/smoke_test.py normal   <사진폴더>
    python scripts/smoke_test.py ai-slow  <사진폴더>
    python scripts/smoke_test.py ai-down  <사진폴더>
    python scripts/smoke_test.py redis-down <사진폴더>
    python scripts/smoke_test.py all      <사진폴더>     # 넷을 차례로

조건 하나만 바꿔서 원인을 분명히 본다. 컨테이너를 끄고 켜는 건 안내만 하고 사람이 한다.
"""

import sys

from _common import (
    accept, ask, check_ai_mode, check_env, login, pick_images,
    poll, run_tag, save_results, stop, upload,
)

# 조건 → (사람이 할 일, 되돌리는 일, 기대 결과)
CASES = {
    "normal": (
        None,
        None,
        {"accept": 202, "final": "SUCCESS"},
    ),
    "ai-slow": (
        "AI 서버 CPU를 줄이세요:  docker update --cpus 0.5 kimchi_fastapi",
        "원래대로:  docker compose up -d --force-recreate fastapi",
        {"accept": 202, "final": "SUCCESS"},
    ),
    "ai-down": (
        "AI 서버를 끄세요:  docker compose stop fastapi",
        "다시 켜세요:  docker compose start fastapi",
        {"accept": 202, "final": "FAILED"},
    ),
    "redis-down": (
        "Redis를 끄세요:  docker compose stop redis",
        "다시 켜세요:  docker compose start redis",
        {"accept": 503, "final": None},          # 접수 단계에서 막혀야 한다
    ),
}


def run_case(session, name, image):
    setup, restore, expect = CASES[name]
    record = {"scenario": name, "image_id": image["id"], "image_name": image.get("original_name")}

    if setup:
        record["setup_at"] = ask(setup)

    code, body, accept_ms = accept(session, image["id"])
    record.update({"accept_status": code, "accept_ms": accept_ms, "accept_body": body})
    print(f"  접수: HTTP {code} ({accept_ms}ms)")

    if code == 200:
        print("  !! 이미 검사한 사진입니다. 실행 번호가 겹쳤습니다.")
        record["final"] = "ALREADY_INSPECTED"
    elif code == 202:
        job_id = body.get("job_id")
        record["job_id"] = job_id
        final, result, total_ms = poll(session, job_id)
        record.update({"final": final, "poll_ms": total_ms, "result": result})
        print(f"  결과: {final} ({total_ms}ms)")
        if final == "FAILED":
            print(f"        {result.get('error', {}).get('code')}")
        elif final == "SUCCESS":
            print(f"        판정 {result.get('decision')} / 검출 {len(result.get('detections', []))}개")
    else:
        record["final"] = None
        print(f"        {body.get('error', {}).get('code')}")

    ok = (code == expect["accept"]) and (record.get("final") == expect["final"])
    record["pass"] = ok
    print(f"  {'PASS' if ok else 'FAIL'}  (기대: 접수 {expect['accept']}, 결과 {expect['final']})")

    if restore:
        record["restore_at"] = ask(restore)
    return record


def main():
    if len(sys.argv) < 3:
        stop(f"사용법: python scripts/smoke_test.py [{'|'.join(CASES)}|all] <사진폴더>")
    name, folder = sys.argv[1], sys.argv[2]
    if name != "all" and name not in CASES:
        stop(f"모르는 조건입니다: {name}  (쓸 수 있는 것: {', '.join(CASES)}, all)")

    names = list(CASES) if name == "all" else [name]

    check_env()
    check_ai_mode()
    session = login()

    tag = run_tag("smk")
    images = upload(session, pick_images(folder, len(names)), tag)
    if len(images) < len(names):
        stop(f"사진이 모자랍니다: {len(images)}장 올라감 / {len(names)}건 필요")

    records = []
    for i, case in enumerate(names):
        print(f"\n[{case}]")
        records.append(run_case(session, case, images[i]))

    passed = sum(1 for r in records if r["pass"])
    print("\n" + "=" * 60)
    for r in records:
        print(f"  {'PASS' if r['pass'] else 'FAIL'}  {r['scenario']:<12} {r.get('final')}")
    print("=" * 60)
    print(f"PASS: {passed} / {len(records)}" if passed == len(records) else f"FAIL: {len(records) - passed}건 기대와 다름")

    save_results(f"smoke_{name}", {"run_tag": tag, "cases": records})
    sys.exit(0 if passed == len(records) else 1)


if __name__ == "__main__":
    main()
