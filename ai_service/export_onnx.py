"""학습된 .pt 모델을 .onnx로 변환한다. 내 PC에서 한 번만 실행한다.

사용법: python export_onnx.py 모델.pt 저장할이름.onnx
dynamic=True : .pt와 같은 크기로 추론하기 위해 입력 크기를 고정하지 않는다.
.onnx도 .pt와 같은 모델(NDA)이다. Git과 Docker 이미지에 넣지 않는다.
"""
import shutil
import sys
import tempfile
from pathlib import Path

from ultralytics import YOLO

source, target = Path(sys.argv[1]), Path(sys.argv[2])
if target.suffix != ".onnx":
    sys.exit("저장할 이름은 .onnx로 끝나야 합니다")

# 변환 결과는 원본 옆에 생기므로 임시 폴더의 복사본으로 작업한다
with tempfile.TemporaryDirectory() as tmp:
    copy = Path(tmp) / "model.pt"
    shutil.copy(source, copy)
    model = YOLO(copy)
    made = model.export(format="onnx", imgsz=1920, dynamic=True, simplify=True, opset=17)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(made, target)

print("클래스:", model.names)
print("저장:", target, f"{target.stat().st_size / 1e6:.1f}MB")