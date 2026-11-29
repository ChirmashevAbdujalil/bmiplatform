"""Turar joy moduli: rollar bo‘yicha ko‘rinish doirasi (ANDTI RENT qoidalari asosida).

Rektor, moderator, administrator — butun institut; dekanat — o‘z fakulteti;
kafedra — o‘z kafedrasi; o‘qituvchi (tyutor) — o‘ziga biriktirilgan talabalar va o‘zi
mas’ul xonadonlar; talaba — faqat o‘zi.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q


def housing_required(*roles):
    """Turar joy moduliga kirish. roles berilsa — faqat shu rollar (+ administrator)."""

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.has_housing:
                raise PermissionDenied("Turar joy monitoringi moduliga kirish huquqingiz yo‘q.")
            if roles and not (user.is_admin_role or user.role in roles):
                raise PermissionDenied("Bu amal uchun huquqingiz yo‘q.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def scope_residents(user):
    from accounts.models import User

    qs = User.objects.filter(role=User.Role.STUDENT, is_active=True).select_related(
        "faculty", "department", "student_profile", "student_profile__direction",
        "residence", "residence__tutor", "residence__house",
    )
    if user.is_housing_global:
        return qs
    if user.is_dekanat:
        return qs.filter(faculty=user.faculty)
    if user.is_kafedra:
        return qs.filter(department=user.department)
    if user.is_teacher:
        return qs.filter(residence__tutor=user)
    if user.is_student:
        return qs.filter(pk=user.pk)
    return qs.none()


def scope_houses(user):
    from .models import RentalHouse

    qs = RentalHouse.objects.select_related("responsible")
    if user.is_housing_global:
        return qs
    if user.is_teacher:
        return qs.filter(Q(responsible=user) | Q(residents__tutor=user)).distinct()
    if user.is_kafedra:
        return qs.filter(
            Q(residents__student__department=user.department) | Q(responsible__department=user.department)
            | Q(responsible=user)
        ).distinct()
    if user.is_dekanat:
        return qs.filter(
            Q(residents__student__faculty=user.faculty) | Q(responsible__faculty=user.faculty) | Q(responsible=user)
        ).distinct()
    if user.is_student:
        return qs.filter(residents__student=user)
    return qs.none()


def scope_inspections(user):
    from .models import Inspection

    qs = Inspection.objects.select_related("house", "teacher", "faculty", "department")
    if user.is_housing_global:
        return qs
    if user.is_dekanat:
        return qs.filter(faculty=user.faculty)
    if user.is_kafedra:
        return qs.filter(department=user.department)
    if user.is_teacher:
        return qs.filter(teacher=user)
    if user.is_student:
        return qs.filter(students=user)
    return qs.none()


def scope_problems(user):
    from .models import ProblemTask

    qs = ProblemTask.objects.select_related("house")
    if user.is_housing_global:
        return qs
    houses = scope_houses(user).values("pk")
    cond = Q(house__in=houses)
    if user.is_teacher or user.is_kafedra:
        cond |= Q(responsible_person__icontains=user.last_name or user.username)
    return qs.filter(cond).distinct()


def scope_tutors(user):
    from accounts.models import User

    qs = User.objects.filter(role=User.Role.TEACHER, is_active=True).select_related(
        "department", "department__faculty", "teacher_profile")
    if user.is_housing_global:
        return qs
    if user.is_dekanat:
        return qs.filter(department__faculty=user.faculty)
    if user.is_kafedra:
        return qs.filter(department=user.department)
    return qs.none()


def can_inspect(user, house):
    return not user.is_student and user.has_housing and scope_houses(user).filter(pk=house.pk).exists()
