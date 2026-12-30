"""ONNX Runtime으로 YOLO11 추론 (PyTorch, ultralytics 없이)

ultralytics의 model.predict()가 하던 일을 같은 순서로 한다.
전처리(비율 유지 축소 + 회색 여백) → 추론 → 신뢰도 거르기 → 겹친 박스 제거(NMS) → 원본 좌표로 되돌리기
"""

import ast
from time import perf_counter

import cv2
import numpy as np
import onnxruntime as ort

STRIDE = 32          # YOLO11 입력은 가로세로가 32의 배수여야 한다
NMS_IOU = 0.7        # ultralytics predict 기본값
MAX_DET = 300        # ultralytics predict 기본값


def letterbox(image, imgsz):
    """긴 변을 imgsz에 맞추고, 32의 배수가 되도록 회색(114) 여백을 붙인다"""
    h, w = image.shape[:2]
    scale = min(imgsz / h, imgsz / w)
    new_w, new_h = round(w * scale), round(h * scale)
    pad_w, pad_h = ((imgsz - new_w) % STRIDE) / 2, ((imgsz - new_h) % STRIDE) / 2
    if (w, h) != (new_w, new_h):
        image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    top, bottom = round(pad_h - 0.1), round(pad_h + 0.1)
    left, right = round(pad_w - 0.1), round(pad_w + 0.1)
    image = cv2.copyMakeBorder(image, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(114, 114, 114))
    return image, scale, left, top


def nms(boxes, scores, iou_limit):
    """신뢰도 높은 박스부터 남기고, 많이 겹치는 박스는 버린다"""
    order = scores.argsort(kind="stable")[::-1]
    area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    keep = []
    while order.size and len(keep) < MAX_DET:
        i, rest = order[0], order[1:]
        keep.append(i)
        w = np.minimum(boxes[i, 2], boxes[rest, 2]) - np.maximum(boxes[i, 0], boxes[rest, 0])
        h = np.minimum(boxes[i, 3], boxes[rest, 3]) - np.maximum(boxes[i, 1], boxes[rest, 1])
        inter = w.clip(0) * h.clip(0)
        order = rest[inter / (area[i] + area[rest] - inter + 1e-7) <= iou_limit]
    return keep


class Detector:
    def __init__(self, path):
        options = ort.SessionOptions()
        options.enable_cpu_mem_arena = False   # 추론이 끝나면 메모리를 돌려준다 (작은 서버용)
        self.session = ort.InferenceSession(path, options, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        # 클래스 이름은 변환할 때 .onnx 안에 저장된 값을 쓴다
        self.names = ast.literal_eval(self.session.get_modelmeta().custom_metadata_map["names"])

    def predict(self, image, imgsz, conf):
        """BGR 이미지 1장 → ([(class_id, 신뢰도, [x1, y1, x2, y2])], 추론 시간 ms)"""
        boxed, scale, left, top = letterbox(image, imgsz)
        # BGR → RGB, HWC → CHW, 0~255 → 0~1
        x = np.ascontiguousarray(boxed[:, :, ::-1].transpose(2, 0, 1)[None], dtype=np.float32) / 255

        started = perf_counter()
        output = self.session.run(None, {self.input_name: x})[0][0].T   # (후보 수, 4 + 클래스 수)
        inference_ms = (perf_counter() - started) * 1000

        if output.shape[1] != 4 + len(self.names):
            raise ValueError(f"모델 출력 모양이 다릅니다: {output.shape}")
        scores = output[:, 4:].max(axis=1)
        output, scores = output[scores > conf], scores[scores > conf]
        classes = output[:, 4:].argmax(axis=1)
        center, half = output[:, :2], output[:, 2:4] / 2
        boxes = np.concatenate([center - half, center + half], axis=1)

        # 클래스마다 좌표를 멀리 떨어뜨려 다른 클래스끼리는 비교하지 않게 한다
        keep = nms(boxes + classes[:, None] * 7680, scores, NMS_IOU)

        h, w = image.shape[:2]
        boxes = (boxes[keep] - [left, top, left, top]) / scale
        boxes = boxes.clip(0, [w, h, w, h])
        found = [(int(c), float(s), b.tolist()) for c, s, b in zip(classes[keep], scores[keep], boxes)]
        return found, inference_ms