"""같은 사진을 .pt(ultralytics)와 .onnx(detector.py)로 추론해 결과를 비교한다. 내 PC에서만 실행한다.

사용법: python compare_onnx.py 모델.pt 모델.onnx 사진폴더 [장수, 기본 100]
"""
import random
import sys
from pathlib import Path

import cv2
from ultralytics import YOLO

from detector import Detector

IMGSZ, CONF_MIN = 1920, 0.10          # main.py와 같은 값
JUDGE = 0.5                           # Django 판정 기준
BOX_TOL, CONF_TOL = 3, 0.01           # 같은 박스로 볼 좌표(px)와 신뢰도 차이

pt, onnx = YOLO(sys.argv[1]), Detector(sys.argv[2])
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 100
photos = sorted(p for p in Path(sys.argv[3]).rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"})
photos = random.Random(0).sample(photos, min(limit, len(photos)))
if not photos:
    sys.exit("사진이 없습니다")

if pt.names != onnx.names:
    sys.exit("클래스 이름이 다릅니다")

total = different = judge_different = read = 0
max_box = max_conf = 0.0
for photo in photos:
    image = cv2.imread(str(photo))
    if image is None:
        print("읽지 못함:", photo.name)
        continue
    read += 1
    boxes = pt.predict(image, imgsz=IMGSZ, conf=CONF_MIN, device="cpu", verbose=False)[0].boxes
    a = list(zip(map(int, boxes.cls.tolist()), boxes.conf.tolist(), boxes.xyxy.tolist()))
    b = onnx.predict(image, IMGSZ, CONF_MIN)[0]
    total += len(a)

    # .pt 박스마다 클래스, 신뢰도, 좌표가 거의 같은 .onnx 박스를 하나씩 짝짓는다
    left, missing = list(b), 0
    for cls, conf, xyxy in a:
        best = None
        for item in left:
            box = max(abs(p - q) for p, q in zip(xyxy, item[2]))
            gap = abs(conf - item[1])
            if item[0] == cls and box <= BOX_TOL and gap <= CONF_TOL and (best is None or box < best[0]):
                best = (box, gap, item)
        if best is None:
            missing += 1
            continue
        max_box, max_conf = max(max_box, best[0]), max(max_conf, best[1])
        left.remove(best[2])
    if missing or left:
        different += 1
        print(f"다름: {photo.name} (.pt에만 {missing}개, .onnx에만 {len(left)}개)")
    # 판정에 쓰는 기준(0.5) 이상 클래스가 같은지
    if {c for c, s, _ in a if s >= JUDGE} != {c for c, s, _ in b if s >= JUDGE}:
        judge_different += 1

print(f"\n비교한 사진 {read}장, .pt 박스 {total}개")
print(f"박스가 다른 사진 {different}장 / 신뢰도 {JUDGE} 이상 클래스가 다른 사진 {judge_different}장")
print(f"짝지은 박스의 최대 차이: 좌표 {max_box:.3f}px, 신뢰도 {max_conf:.5f}")
print("결과:", "같음" if read and total and not different and not judge_different else "확인 필요")
