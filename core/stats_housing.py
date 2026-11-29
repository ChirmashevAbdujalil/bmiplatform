"""Ijara (turar joy) moduli uchun portal ko‘rsatkichlari."""
from .modules import Stat


def housing_stats(user):
    from housing.models import ProblemTask, Residence
    from housing.permissions import scope_problems, scope_residents
    from housing.views import _status_counts

    if user.is_student:
        r = Residence.objects.filter(student=user).select_related("tutor").first()
        status = r.get_status_display() if r else "Kuzatilmagan"
        tone = {"yaxshi": "green", "xavfli": "red", "qoniqarsiz": "red"}.get(getattr(r, "status", ""), "amber")
        return [Stat("Turar joy holati", status, tone),
                Stat("Toifa", r.get_housing_type_display() if r else "—")]
    s = _status_counts(scope_residents(user))
    return [
        Stat("Tyutorlikdagi talabalar" if user.is_teacher else "Talabalar", s["total"]),
        Stat("O‘rganilgan", f"{s['coverage']}%", "green"),
        Stat("Xavfli / ogohlantirish", s["problems"], "red"),
        Stat("Ochiq muammolar", scope_problems(user).exclude(status=ProblemTask.Status.HAL).count(), "amber"),
    ]
