# 0009: AIModel에 kimchi_yolo_v4_1s 1줄 추가 (테이블 구조 변경 없음, 12/9 결정)
# ai_service의 MODEL_KEY가 kimchi_yolo_v4_1s로 바뀌면 inspect가 이 줄을 찾아 InferenceEvent에 연결한다.
# 기존 kimchi_yolo_v1 줄은 그대로 둔다 (기존 검사 기록이 참조, AI 서버가 바뀌기 전에도 502가 나지 않게)

from django.db import migrations

MODEL_KEY = "kimchi_yolo_v4_1s"   # ai_service/main.py의 MODEL_KEY와 같아야 한다
VERSION = "v4_1s"


def seed_aimodel_v4_1s(apps, schema_editor):
    AIModel = apps.get_model("kimchi", "AIModel")
    AIModel.objects.get_or_create(
        model_key=MODEL_KEY,
        defaults={"version": VERSION, "status": "ACTIVE"},
    )


def unseed_aimodel_v4_1s(apps, schema_editor):
    # migrate kimchi 0008로 되돌릴 때: 이 모델로 저장된 결과가 없을 때만 지운다
    AIModel = apps.get_model("kimchi", "AIModel")
    InferenceEvent = apps.get_model("kimchi", "InferenceEvent")
    model = AIModel.objects.filter(model_key=MODEL_KEY).first()
    if model and not InferenceEvent.objects.filter(ai_model=model).exists():
        model.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("kimchi", "0008_device_not_null"),
    ]

    operations = [
        migrations.RunPython(seed_aimodel_v4_1s, unseed_aimodel_v4_1s),
    ]
