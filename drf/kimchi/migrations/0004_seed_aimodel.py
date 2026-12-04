# 0004: AIModel 기본 1줄 입력 (테이블 구조 변경 없음)
# inspect가 AI 서버 응답의 model_key로 이 줄을 찾아 InferenceEvent에 연결한다.

from django.db import migrations

MODEL_KEY = "kimchi_yolo_v1"   # ai_service/main.py의 MODEL_KEY와 같아야 한다


def seed_aimodel(apps, schema_editor):
    AIModel = apps.get_model("kimchi", "AIModel")
    AIModel.objects.get_or_create(
        model_key=MODEL_KEY,
        defaults={"version": "v1.0", "status": "ACTIVE"},
    )


def unseed_aimodel(apps, schema_editor):
    # migrate kimchi 0003으로 되돌릴 때: 이 모델로 저장된 결과가 없을 때만 지운다
    AIModel = apps.get_model("kimchi", "AIModel")
    InferenceEvent = apps.get_model("kimchi", "InferenceEvent")
    model = AIModel.objects.filter(model_key=MODEL_KEY).first()
    if model and not InferenceEvent.objects.filter(ai_model=model).exists():
        model.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("kimchi", "0003_detectionresult_ix_det_class_valid_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_aimodel, unseed_aimodel),
    ]
