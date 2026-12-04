from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """사용자 1명 (06 문서 kimchi_user)"""

    # True = 관리자, False = 작업자
    is_director = models.BooleanField(default=False)
