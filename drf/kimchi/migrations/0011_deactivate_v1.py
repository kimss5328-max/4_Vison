# 12/10 결정 (코드최적화 1번 검토 7번): 예전 모델 kimchi_yolo_v1을 INACTIVE로
# - 모델 줄은 지우지 않는다 (검사 결과가 가리키는 이력)
# - ACTIVE는 서비스 중인 모델(kimchi_yolo_v4_1s) 하나만
# - 앞으로 모델을 바꿀 때도 새 seed migration에서 이전 모델을 INACTIVE로 바꾼다

from django.db import migrations

OLD_MODEL_KEY = "kimchi_yolo_v1"


def deactivate(apps, schema_editor):
    AIModel = apps.get_model("kimchi", "AIModel")
    AIModel.objects.filter(model_key=OLD_MODEL_KEY).update(status="INACTIVE")


def reactivate(apps, schema_editor):
    """되돌리기(migrate kimchi 0010)를 하면 다시 ACTIVE로"""
    AIModel = apps.get_model("kimchi", "AIModel")
    AIModel.objects.filter(model_key=OLD_MODEL_KEY).update(status="ACTIVE")


class Migration(migrations.Migration):

    dependencies = [
        ("kimchi", "0010_remove_uploadedimage_device_and_more"),
    ]

    operations = [
        migrations.RunPython(deactivate, reactivate),
    ]