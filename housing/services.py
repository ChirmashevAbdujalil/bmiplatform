"""Turar joy moduli biznes-mantiqi (ANDTI RENT page.tsx dagi handlerlar)."""
import io
import random
from datetime import timedelta

from django.core.files.base import ContentFile
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.notify import notify, role_users

from . import scoring
from .models import ANDIJON_LAT, ANDIJON_LNG, Inspection, InspectionPhoto, ProblemTask, RentalHouse, Residence


def house_residents(house):
    return list(User.objects.filter(residence__house=house, is_active=True).select_related(
        "student_profile", "faculty", "department"))


def compress_image(uploaded, max_dim=1200, quality=72):
    """Rasmni avtomatik siqish (max 1200px, JPEG 72%) — xotira to‘lmasligi uchun."""
    from PIL import Image, ImageOps

    img = Image.open(uploaded)
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((max_dim, max_dim))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True)
    return ContentFile(buf.getvalue(), name="foto.jpg")


@transaction.atomic
def save_inspection(house, user, data, photos=()):
    """Anketani saqlash: akt yaratiladi, xonadon va talabalar holati yangilanadi,
    xavfli holatda avtomatik topshiriq ochiladi."""
    residents = house_residents(house)
    data = dict(data)
    data["students_count"] = len(residents) or 1
    result = scoring.compute(data)
    first = residents[0] if residents else None
    profile = getattr(first, "student_profile", None) if first else None
    today = timezone.localdate()

    inspection = Inspection(
        house=house,
        house_address=house.address,
        neighborhood=house.neighborhood,
        student_names=", ".join(s.full_name for s in residents),
        group=profile.group_name if profile else "",
        faculty=(first.faculty if first else None) or user.faculty,
        department=(first.department if first else None) or user.department,
        teacher=user,
        teacher_name=user.full_name,
        inspector_name=data.pop("inspector_name", "") or "",
        visit_date=today,
        **{k: v for k, v in data.items() if k in {f.name for f in Inspection._meta.fields}},
        **{k: v for k, v in result.items()},
    )
    if not inspection.notes:
        inspection.notes = f"Xonadon o‘rganildi. Ball: {result['total_score']}/100."
    if not inspection.assigned_measures:
        inspection.assigned_measures = (
            "Xavfli holatni zudlik bilan bartaraf etish topshirildi."
            if result["has_critical_hazard"] else "Kamchiliklar aniqlanmadi."
        )
    inspection.save()
    inspection.act_number = f"AKT-{today.year}/{inspection.pk:04d}"
    inspection.save(update_fields=["act_number"])
    inspection.students.set(residents)
    for f in photos:
        try:
            InspectionPhoto.objects.create(inspection=inspection, image=compress_image(f))
        except Exception:  # noqa: BLE001 — rasm emas yoki buzilgan fayl e’tiborsiz qoldiriladi
            continue

    # Xonadon reytingini yangilash
    house.condition_score = result["total_score"]
    house.rating = result["rating"]
    house.last_visited_at = today
    if data.get("gps_verified"):
        house.latitude, house.longitude = data["latitude"], data["longitude"]
    house.save()

    # Shu xonadondagi talabalarning holatini yangilash
    Residence.objects.filter(house=house).update(status=result["rating"], last_visited_at=today)

    # Xavfli holat aniqlansa — avtomatik vazifa
    task = None
    if result["has_critical_hazard"]:
        task = ProblemTask.objects.create(
            house=house,
            house_address=house.address,
            student_name=inspection.student_names,
            inspection=inspection,
            title=("Qo‘lbola nostandart pechni bartaraf etish (Is gazi xavfi)"
                   if data.get("heating_system") == "qolbola"
                   else "Xonadondagi nosozlik va xavfsizlik kamchiligini bartaraf etish"),
            description=inspection.notes or "Xonadonda xavfsizlikka zid holat aniqlangan.",
            responsible_person=f"{user.full_name} / Kafedra",
            deadline=today + timedelta(days=3),
            priority=ProblemTask.Priority.YUQORI,
            created_by=user,
        )
        url = reverse("housing:problems")
        recipients = []
        if inspection.department:
            recipients += list(role_users(User.Role.KAFEDRA, department=inspection.department))
        if inspection.faculty:
            recipients += list(role_users(User.Role.DEKANAT, faculty=inspection.faculty))
        recipients += list(role_users(User.Role.MODERATOR))
        notify(recipients, f"Xavfli xonadon aniqlandi: {house.code}", house.address, url, "danger")

    notify(residents, "Turar joyingiz o‘rganildi", f"{inspection.act_number}: {result['total_score']}/100 ball",
           reverse("housing:my"), "info")
    return inspection, task


def create_house(user, cleaned, gps_verified=False):
    house = RentalHouse(**cleaned)
    if not gps_verified:
        house.latitude = round(ANDIJON_LAT + (random.random() - 0.5) * 0.03, 4)
        house.longitude = round(ANDIJON_LNG + (random.random() - 0.5) * 0.03, 4)
    house.bedrooms_count = max(1, (house.rooms_count or 1) - 1)
    house.responsible = user
    house.responsible_name = user.full_name
    house.save()
    return house


def set_problem_status(task, status):
    task.status = status
    task.resolved_at = timezone.localdate() if status == ProblemTask.Status.HAL else None
    task.save(update_fields=["status", "resolved_at"])
    return task
