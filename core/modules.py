"""ANDTI PLATFORM modullari (platformalar) reyestri.

Har bir platforma bitta ``Module`` klassi sifatida e’lon qilinadi: nomi, ikonkasi, kimga ochiqligi,
chap menyusi va portal sahifasidagi qisqa ko‘rsatkichlari. Yangi platforma qo‘shish uchun:

    1. Django ilovasini yarating (masalan ``library``) va URL’larini ulang;
    2. shu faylda ``Module`` dan meros olgan klass yozing;
    3. uni ``MODULES`` ro‘yxatiga qo‘shing.

Portal (bosh sahifa), yon menyu va modul almashtirgich avtomatik yangilanadi.
"""
from dataclasses import dataclass, field

from django.urls import reverse


@dataclass
class MenuItem:
    label: str
    icon: str
    url_name: str
    args: tuple = ()
    query: str = ""
    match: tuple = ()  # faol deb belgilanadigan "namespace:url_name" lar
    badge: int = 0
    badge_tone: str = "gold"

    @property
    def url(self):
        return reverse(self.url_name, args=self.args) + self.query

    def is_active(self, current):
        return current in (self.match or (self.url_name,))


@dataclass
class MenuSection:
    title: str
    items: list = field(default_factory=list)


@dataclass
class Stat:
    label: str
    value: object
    tone: str = "navy"  # navy / green / amber / red / gold


class Module:
    key = ""
    title = ""
    short = ""
    description = ""
    icon = "bi-grid"
    accent = "#1a4d8f"
    gradient = "linear-gradient(135deg,#0b2e59,#1a4d8f)"
    home_url = "core:dashboard"
    namespaces = ()       # shu modulga tegishli URL namespace’lari
    view_names = ()       # boshqa ilovalardagi, lekin shu modulga tegishli sahifalar

    def allowed(self, user):
        return False

    def owns(self, current, namespace):
        return namespace in self.namespaces or current in self.view_names

    def menu(self, user, badges):
        return []

    def stats(self, user):
        return []

    @property
    def url(self):
        return reverse(self.home_url)


# ---------------------------------------------------------------------------
# 1. BMI va ilmiy faoliyat
# ---------------------------------------------------------------------------
class BmiModule(Module):
    key = "bmi"
    title = "BMI va ilmiy faoliyat"
    short = "BMI bo‘limi"
    description = "Bitiruv malakaviy ishi mavzulari, ilmiy rahbarlar, elektron kelishuv va ilmiy ishlarni baholash"
    icon = "bi-mortarboard"
    accent = "#1a4d8f"
    gradient = "linear-gradient(135deg,#0b2e59 0%,#1a4d8f 100%)"
    home_url = "core:bmi"
    namespaces = ("theses", "research")
    view_names = (
        "core:bmi", "core:statistics", "accounts:teacher_list", "accounts:student_list",
        "accounts:teacher_import", "accounts:student_import", "accounts:teacher_create", "accounts:student_create",
        "accounts:teacher_edit", "accounts:student_edit", "accounts:teacher_detail", "accounts:teacher_report",
    )

    def allowed(self, user):
        return user.has_bmi

    def menu(self, user, badges):
        sections = [MenuSection("Asosiy", [
            MenuItem("BMI bosh sahifasi", "bi-grid-1x2", "core:bmi"),
        ])]
        if user.is_teacher:
            sections[0].items.append(MenuItem("Mening ilmiy profilim", "bi-person-badge", "accounts:teacher_detail",
                                              args=(user.pk,), match=("accounts:teacher_detail",)))
        if user.is_manager:
            k = MenuSection("Kontingent", [
                MenuItem("O‘qituvchilar", "bi-person-video3", "accounts:teacher_list",
                         match=("accounts:teacher_list", "accounts:teacher_create", "accounts:teacher_edit")),
                MenuItem("Talabalar", "bi-people", "accounts:student_list",
                         match=("accounts:student_list", "accounts:student_create", "accounts:student_edit")),
            ])
            if user.is_kafedra:
                k.items.append(MenuItem("O‘qituvchilar importi", "bi-file-earmark-word", "accounts:teacher_import"))
            if user.is_dekanat:
                k.items.append(MenuItem("Talabalar importi", "bi-file-earmark-word", "accounts:student_import"))
            sections.append(k)
        if not user.is_student:
            label = "BMI talabalarim" if user.is_teacher else "BMI mavzulari" if user.is_kafedra else "BMI kelishuvi"
            b = MenuSection("Bitiruv ishlari", [
                MenuItem(label, "bi-journal-check", "theses:list", badge=badges.get("theses", 0),
                         match=("theses:list", "theses:detail", "theses:create", "theses:edit")),
            ])
            if user.is_kafedra:
                b.items.append(MenuItem("BMI importi (Word)", "bi-file-earmark-arrow-up", "theses:import"))
            sections.append(b)
        label = ("Ilmiy ishlarim" if user.is_teacher or user.is_student else "Ilmiy ishlar" if user.is_rector
                 else "Ilmiy ishlarni baholash")
        r = MenuSection("Ilmiy faoliyat", [
            MenuItem(label, "bi-journal-richtext", "research:list", badge=badges.get("works", 0),
                     match=("research:list", "research:detail", "research:edit")),
        ])
        if user.is_teacher:
            r.items.append(MenuItem("Ilmiy ish yuklash", "bi-cloud-arrow-up", "research:create"))
        if user.is_sifat or user.is_admin_role:
            r.items.append(MenuItem("Baholash mezonlari", "bi-sliders", "research:criteria",
                                    match=("research:criteria", "research:criterion_edit")))
        if user.is_manager:
            r.items.append(MenuItem("Statistika va reyting", "bi-bar-chart-line", "core:statistics"))
        sections.append(r)
        return sections

    def stats(self, user):
        from research.models import ScientificWork
        from research.services import evaluator_role
        from theses.models import Thesis

        from .permissions import scope_theses, scope_works

        if user.is_student:
            thesis = Thesis.objects.filter(student=user).exclude(status=Thesis.Status.DRAFT).first()
            score = sum((w.final_score or 0) for w in scope_works(user))
            return [Stat("Bitiruv ishi", thesis.get_status_display() if thesis else "Biriktirilmagan",
                         "green" if thesis and thesis.status == "approved" else "navy"),
                    Stat("Ilmiy ball", f"{score:.1f}", "gold")]
        if user.is_teacher:
            works = ScientificWork.objects.filter(teacher=user, status=ScientificWork.Status.APPROVED)
            pending = ScientificWork.objects.filter(teacher=user, status=ScientificWork.Status.PENDING).count()
            return [Stat("BMI talabalari", Thesis.objects.filter(supervisor=user).count()),
                    Stat("Tasdiqlangan ishlar", works.count(), "green"),
                    Stat("Ilmiy ball", f"{sum((w.final_score or 0) for w in works):.1f}", "gold"),
                    Stat("Baholashda", pending, "amber")]
        theses = scope_theses(user)
        out = [Stat("Tasdiqlangan mavzular", theses.filter(status=Thesis.Status.APPROVED).count(), "green")]
        if user.is_dekanat:
            out.append(Stat("Qarorimni kutmoqda", theses.filter(status="pending", dekanat_decision="").count(),
                            "amber"))
        elif user.is_sifat or user.is_admin_role:
            out.append(Stat("Qarorimni kutmoqda", theses.filter(status="pending", sifat_decision="").count(),
                            "amber"))
        else:
            out.append(Stat("Kelishuvda", theses.filter(status=Thesis.Status.PENDING).count(), "amber"))
        role = evaluator_role(user)
        if role:
            out.append(Stat("Bahoyimni kutmoqda", scope_works(user).filter(status="pending").exclude(
                evaluations__role=role).count(), "gold"))
        else:
            out.append(Stat("Tasdiqlangan ilmiy ishlar", scope_works(user).filter(status="approved").count(),
                            "gold"))
        return out


# ---------------------------------------------------------------------------
# 2. Ijara — talabalar turar joyi monitoringi (ANDTI RENT)
# ---------------------------------------------------------------------------
class HousingModule(Module):
    key = "ijara"
    title = "Ijara va turar joy monitoringi"
    short = "Ijara bo‘limi"
    description = "Ijarada yashovchi talabalar xonadonlari, joyida o‘rganish anketasi, aktlar, xarita va hisobotlar"
    icon = "bi-house-heart"
    accent = "#1e7b4f"
    gradient = "linear-gradient(135deg,#0d4a34 0%,#1e7b4f 100%)"
    home_url = "housing:monitoring"
    namespaces = ("housing",)

    def allowed(self, user):
        return user.has_housing

    @property
    def url(self):
        return reverse(self.home_url)

    def menu(self, user, badges):
        if user.is_student:
            return [MenuSection("Asosiy", [
                MenuItem("Mening turar joyim", "bi-house-heart", "housing:my"),
                MenuItem("O‘rganish aktlari", "bi-file-earmark-check", "housing:acts",
                         match=("housing:acts", "housing:act")),
            ])]
        sections = [
            MenuSection("Asosiy", [
                MenuItem("Monitoring", "bi-speedometer2", "housing:monitoring"),
            ]),
            MenuSection("Nazorat va monitoring", [
                MenuItem("Xonadonlar", "bi-houses", "housing:houses"),
                MenuItem("Tyutorlikdagi talabalar" if user.is_teacher else "Turar joy reyestri", "bi-person-lines-fill",
                         "housing:students",
                         match=("housing:students", "housing:residence_edit", "housing:student_create")),
                MenuItem("Xarita (lokatsiya)", "bi-geo-alt", "housing:map"),
                MenuItem("O‘rganish aktlari", "bi-file-earmark-check", "housing:acts",
                         match=("housing:acts", "housing:act", "housing:inspect", "housing:inspect_start")),
                MenuItem("Aniqlangan muammolar", "bi-exclamation-triangle", "housing:problems",
                         badge=badges.get("housing", 0), badge_tone="red"),
            ]),
        ]
        if not user.is_teacher:
            b = MenuSection("Boshqaruv va tahlil", [
                MenuItem("Xodimlar va tyutorlar", "bi-briefcase", "housing:tutors"),
                MenuItem("Tahliliy hisobotlar", "bi-building", "housing:analytics"),
            ])
            if user.is_dekanat:
                b.items.append(MenuItem("Excel import", "bi-file-earmark-excel", "housing:students_import"))
            sections.append(b)
        return sections

    def stats(self, user):
        from .stats_housing import housing_stats

        return housing_stats(user)


MODULES = [BmiModule(), HousingModule()]


def available_modules(user):
    return [m for m in MODULES if m.allowed(user)]


def get_module(key):
    return next((m for m in MODULES if m.key == key), None)


def detect_module(request):
    """Joriy sahifa qaysi platformaga tegishli ekanini aniqlaydi (bo‘lmasa — oxirgi ochilgani)."""
    match = getattr(request, "resolver_match", None)
    if match is None:
        return None
    current = f"{match.namespace}:{match.url_name}"
    if current == "core:dashboard":
        return None  # portal — umumiy bosh sahifa
    user = request.user
    for module in MODULES:
        if module.owns(current, match.namespace) and module.allowed(user):
            request.session["module"] = module.key
            return module
    last = get_module(request.session.get("module", ""))
    return last if last and last.allowed(user) else None
