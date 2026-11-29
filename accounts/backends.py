"""Login yoki telefon raqami orqali kirish (ANDTI RENT’dagi kabi)."""
import re

from django.contrib.auth.backends import ModelBackend

from .models import User


def normalize_phone(value):
    digits = re.sub(r"\D", "", value or "")
    return digits[-9:] if len(digits) >= 9 else ""


class LoginOrPhoneBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        username = username.strip()
        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            tail = normalize_phone(username)
            if tail and len(re.sub(r"\D", "", username)) >= 9:
                candidates = [u for u in User.objects.exclude(phone="").only("id", "phone", "password", "is_active")
                              if normalize_phone(u.phone) == tail]
                user = candidates[0] if len(candidates) == 1 else None
        if user is None:
            User().set_password(password)  # vaqt bo‘yicha hujumlarga qarshi
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return User.objects.get(pk=user.pk)
        return None
