# 0007: 장치 PC-01 기본 1줄 입력 + 기존 이미지에 장치 연결 (테이블 구조 변경 없음)
# 0008에서 uploadedimage.device_id를 NULL 불가로 바꾸기 전에, 비어 있는 값을 먼저 채운다.

from django.db import migrations

DEVICE_CODE = "PC-01"   # .env의 DEVICE_CODE 기본값과 같아야 한다


def seed_device(apps, schema_editor):
    Device = apps.get_model("kimchi", "Device")
    UploadedImage = apps.get_model("kimchi", "UploadedImage")
    device, _ = Device.objects.get_or_create(
        device_code=DEVICE_CODE,
        defaults={"device_type": "PC", "device_status": True},
    )
    # 0006 이전에 올린 이미지는 장치가 비어 있다 → PC-01로 채운다
    UploadedImage.objects.filter(device__isnull=True).update(device=device)


def unseed_device(apps, schema_editor):
    # migrate kimchi 0006으로 되돌릴 때: 이미지 연결을 비우고 PC-01을 지운다
    Device = apps.get_model("kimchi", "Device")
    UploadedImage = apps.get_model("kimchi", "UploadedImage")
    device = Device.objects.filter(device_code=DEVICE_CODE).first()
    if device:
        UploadedImage.objects.filter(device=device).update(device=None)
        device.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("kimchi", "0006_device_link"),
    ]

    operations = [
        migrations.RunPython(seed_device, unseed_device),
    ]