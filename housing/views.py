"""Talabalar turar joyi monitoringi sahifalari (ANDTI RENT’ning barcha bo‘limlari)."""
import json
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.forms import StudentForm
from accounts.models import User
from accounts.services import generate_password
from core.filters import paginate
from core.models import Department, Faculty
from core.notify import audit

from . import excel, services
from .forms import (
    ExcelImportForm, HouseForm, InspectionForm, ProblemForm, ResidenceForm, tutor_choices_for,
)
from .models import Inspection, ProblemTask, RentalHouse, Residence
from .permissions import (
    can_inspect, housing_required, scope_houses, scope_inspections, scope_problems, scope_residents, scope_tutors,
)
from .scoring import APPLIANCES

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PROBLEM_STATUSES = ("xavfli", "ogohlantirish", "qoniqarsiz")


# ---------------------------------------------------------------------------
# Yordamchi hisob-kitoblar
# ---------------------------------------------------------------------------
def _status_counts(students):
    rows = list(students.values_list("residence__status", flat=True))
    total = len(rows)
    inspected = sum(1 for s in rows if s and s != "kuzatilmagan")
    good = sum(1 for s in rows if s == "yaxshi")
    sat = sum(1 for s in rows if s in ("qoniqarli", "ogohlantirish"))
    poor = sum(1 for s in rows if s in ("xavfli", "qoniqarsiz"))
    problems = sum(1 for s in rows if s in PROBLEM_STATUSES)
    if inspected:
        good_pct = round(good * 100 / inspected)
        sat_pct = round(sat * 100 / inspected)
        poor_pct = max(0, 100 - good_pct - sat_pct)
    else:
        good_pct = sat_pct = poor_pct = 0
    return {
        "total": total, "inspected": inspected, "uninspected": max(0, total - inspected), "problems": problems,
        "good": good, "sat": sat, "poor": poor, "good_pct": good_pct, "sat_pct": sat_pct, "poor_pct": poor_pct,
        "coverage": round(inspected * 100 / total) if total else 0,
    }


def _ranking(students, key):
    """Raqobat reytingi: key = 'faculty' | 'department' | 'tutor'."""
    data = {}
    for s in students.select_related("residence__tutor"):
        if key == "tutor":
            tutor = s.residence.tutor if hasattr(s, "residence") else None
            name = tutor.full_name if tutor else "Tyutor biriktirilmagan"
        else:
            obj = getattr(s, key)
            name = obj.name if obj else "—"
        d = data.setdefault(name, {"name": name, "total": 0, "inspected": 0, "critical": 0})
        d["total"] += 1
        status = s.residence.status if hasattr(s, "residence") else "kuzatilmagan"
        if status != "kuzatilmagan":
            d["inspected"] += 1
        if status in ("xavfli", "qoniqarsiz"):
            d["critical"] += 1
    rows = list(data.values())
    for r in rows:
        r["percent"] = min(100, round(r["inspected"] * 100 / r["total"])) if r["total"] else 0
    return sorted(rows, key=lambda r: (-r["percent"], -r["total"]))


def _scope_title(user):
    if user.is_housing_global:
        return "Institut bo‘yicha umumiy ko‘rsatkichlar"
    if user.is_dekanat:
        return f"{user.faculty} ko‘rsatkichlari" if user.faculty else "Fakultet ko‘rsatkichlari"
    if user.is_kafedra:
        return f"{user.department} ko‘rsatkichlari" if user.department else "Kafedra ko‘rsatkichlari"
    return "Sizga biriktirilgan talabalar ko‘rsatkichlari"


# ---------------------------------------------------------------------------
# 1. Monitoring bosh sahifasi
# ---------------------------------------------------------------------------
@housing_required()
def monitoring(request):
    user = request.user
    if user.is_student:
        return redirect("housing:my")
    students = scope_residents(user)
    stats = _status_counts(students)
    view = request.GET.get("reyting", "default")
    if user.is_dekanat and view != "faculties":
        ranking, ranking_title, col = _ranking(students, "department"), \
            f"{user.faculty} — Kafedralar bo‘yicha monitoring reytingi", "Kafedra nomi"
    elif user.is_kafedra and view != "faculties":
        ranking, ranking_title, col = _ranking(students, "tutor"), \
            f"{user.department} — O‘qituvchilar (tyutorlar) bo‘yicha monitoring reytingi", "O‘qituvchi / tyutor"
    elif user.is_teacher:
        ranking, ranking_title, col = [], "", ""
    else:
        all_students = User.objects.filter(role=User.Role.STUDENT, is_active=True).select_related("faculty",
                                                                                                 "residence")
        ranking, ranking_title, col = _ranking(all_students, "faculty"), \
            "Fakultetlar bo‘yicha monitoring reytingi (raqobat ko‘rsatkichi)", "Fakultet nomi"
    my_students = []
    if user.is_teacher:
        my_students = students.order_by("residence__status", "last_name")
    return render(request, "housing/monitoring.html", {
        "stats": stats,
        "scope_title": _scope_title(user),
        "ranking": ranking,
        "ranking_title": ranking_title,
        "ranking_col": col,
        "ranking_view": view,
        "recent_acts": scope_inspections(user)[:6],
        "acts_total": scope_inspections(user).count(),
        "my_students": my_students,
        "open_problems": scope_problems(user).exclude(status=ProblemTask.Status.HAL).count(),
    })


# ---------------------------------------------------------------------------
# 2. Xonadonlar reyestri
# ---------------------------------------------------------------------------
@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def houses(request):
    user = request.user
    form = HouseForm(request.POST or None, prefix="h")
    if request.method == "POST":
        if form.is_valid():
            data = dict(form.cleaned_data)
            gps = bool(data.pop("gps_verified", False)) and data.get("latitude") and data.get("longitude")
            if not gps:
                data.pop("latitude", None)
                data.pop("longitude", None)
            house = services.create_house(user, data, gps_verified=bool(gps))
            audit(user, "Ijara xonadoni qo‘shildi", str(house))
            messages.success(request, "Yangi ijara xonadoni muvaffaqiyatli qo‘shildi! ✓")
            return redirect("housing:houses")
        messages.error(request, "Formadagi xatolarni tuzating.")
    qs = scope_houses(user).annotate(residents_count=Count("residents", distinct=True))
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(address__icontains=q) | Q(neighborhood__icontains=q) | Q(landlord_name__icontains=q)
                       | Q(code__icontains=q))
    if request.GET.get("district"):
        qs = qs.filter(district=request.GET["district"])
    if request.GET.get("rating"):
        qs = qs.filter(rating=request.GET["rating"])
    houses_list = list(qs.prefetch_related("residents__student__student_profile"))
    for h in houses_list:
        residents = [r.student for r in h.residents.all() if r.student.is_active]
        h.people = residents
        h.area_per_student = round(h.living_area / len(residents)) if residents else h.living_area
    return render(request, "housing/houses.html", {
        "houses": houses_list,
        "form": form,
        "districts": scope_houses(user).values_list("district", flat=True).distinct().order_by("district"),
        "open_modal": request.method == "POST",
    })


# ---------------------------------------------------------------------------
# 3. Talabalar reyestri va turar joylari
# ---------------------------------------------------------------------------
def _filtered_residents(request):
    user = request.user
    qs = scope_residents(user)
    p = request.GET
    q = (p.get("q") or "").strip()
    if q:
        cond = Q()
        for word in q.split():
            cond &= (Q(last_name__icontains=word) | Q(first_name__icontains=word)
                     | Q(student_profile__group_name__icontains=word) | Q(residence__address__icontains=word)
                     | Q(residence__tutor__last_name__icontains=word) | Q(residence__district__icontains=word)
                     | Q(student_profile__student_id__icontains=word))
        qs = qs.filter(cond)
    if p.get("housing"):
        qs = qs.filter(residence__housing_type=p["housing"])
    status = p.get("status", "")
    if status == "inspected":
        qs = qs.exclude(residence__status="kuzatilmagan")
    elif status in ("uninspected", "kuzatilmagan"):
        qs = qs.filter(residence__status="kuzatilmagan")
    elif status == "problems":
        qs = qs.filter(residence__status__in=PROBLEM_STATUSES)
    elif status == "qoniqarli":
        qs = qs.filter(residence__status__in=("qoniqarli", "ogohlantirish"))
    elif status:
        qs = qs.filter(residence__status=status)
    if p.get("faculty", "").isdigit():
        qs = qs.filter(faculty_id=p["faculty"])
    if p.get("course", "").isdigit():
        qs = qs.filter(student_profile__course=p["course"])
    if p.get("direction", "").isdigit():
        qs = qs.filter(student_profile__direction_id=p["direction"])
    if p.get("tutor", "").isdigit():
        qs = qs.filter(residence__tutor_id=p["tutor"])
    gender = p.get("gender")
    if gender:
        ids = [s.pk for s in qs if hasattr(s, "residence") and s.residence.gender_value == gender]
        qs = qs.filter(pk__in=ids)
    return qs.order_by("last_name", "first_name")


@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def students(request):
    user = request.user
    qs = _filtered_residents(request)
    if request.GET.get("export") == "xlsx":
        audit(user, "Turar joy reyestri Excel’ga yuklandi")
        return FileResponse(excel.export_students(qs), as_attachment=True,
                            filename=f"ADTI_Talabalar_Royxati_{timezone.localdate():%Y-%m-%d}.xlsx",
                            content_type=XLSX)
    base = scope_residents(user)
    from core.models import Direction

    directions = Direction.objects.filter(pk__in=base.values("student_profile__direction")).order_by("name")
    faculties = Faculty.objects.filter(pk__in=base.values("faculty")).order_by("name")
    try:
        per_page = int(request.GET.get("per", 25))
    except ValueError:
        per_page = 25
    return render(request, "housing/students.html", {
        "page": paginate(request, qs, per_page if per_page in (10, 25, 50, 100) else 25),
        "per_page": per_page,
        "faculties": faculties,
        "directions": directions,
        "tutors": scope_tutors(user).order_by("last_name") if not user.is_teacher else [],
        "housing_types": Residence.HousingType.choices,
    })


@housing_required(User.Role.DEKANAT)
def student_create(request):
    """Dekan: yangi talabani turar joy ma’lumotlari bilan kiritish (ANDTI RENT AddStudentModal)."""
    user = request.user
    if not user.faculty and not user.is_admin_role:
        messages.error(request, "Hisobingiz fakultetga biriktirilmagan.")
        return redirect("housing:students")
    sform = StudentForm(request.POST or None, instance=User(role=User.Role.STUDENT), manager=user, prefix="s")
    rform = ResidenceForm(request.POST or None, prefix="r", tutors=tutor_choices_for(user), houses=scope_houses(user))
    if request.method == "POST" and sform.is_valid() and rform.is_valid():
        with transaction.atomic():
            student = sform.save(commit=False)
            student.faculty = sform.cleaned_data.get("faculty") or user.faculty
            student.department = sform.cleaned_data.get("department") or (
                sform.cleaned_data["direction"].department if sform.cleaned_data.get("direction") else None)
            student.username = sform.cleaned_data["student_id"]
            password = generate_password()
            student.set_password(password)
            student.must_change_password = True
            student.save()
            sform.save_profile(student)
            residence = Residence.objects.get(student=student)
            bound = ResidenceForm(request.POST, prefix="r", instance=residence, tutors=tutor_choices_for(user),
                                  houses=scope_houses(user))
            bound.is_valid()
            _save_residence(bound, residence, None)
        audit(user, "Talaba turar joy ma’lumotlari bilan kiritildi", student.full_name)
        messages.success(request, f"Yangi talaba muvaffaqiyatli kiritildi! ✓  Login: {student.username}  •  "
                                  f"Parol: {password}")
        return redirect("accounts:student_detail", student.pk)
    return render(request, "housing/student_form.html", {"sform": sform, "rform": rform,
                                                         "title": "Yangi talaba kiritish"})


def _save_residence(form, residence, old_house=None):
    """old_house — forma tekshirilishidan OLDINGI xonadon (is_valid() instance’ni yangilab yuboradi)."""
    obj = form.save(commit=False)
    if obj.house_id and not obj.address:
        obj.address = obj.house.address
    if obj.house_id and obj.house_id != old_house:
        obj.latitude, obj.longitude = obj.house.latitude, obj.house.longitude
        if obj.house.rating != "kuzatilmagan":
            obj.status = obj.house.rating
            obj.last_visited_at = obj.house.last_visited_at
        from .models import ResidenceHistory

        ResidenceHistory.objects.filter(residence=obj, move_out_date__isnull=True).update(
            move_out_date=timezone.localdate())
        ResidenceHistory.objects.create(residence=obj, house=obj.house, address=obj.house.address,
                                        move_in_date=obj.move_in_date or timezone.localdate())
    obj.save()
    return obj


@housing_required(User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def residence_edit(request, pk):
    """Talabaning turar joyi va tyutorini biriktirish / yangilash."""
    user = request.user
    student = get_object_or_404(scope_residents(user), pk=pk)
    residence, _ = Residence.objects.get_or_create(student=student)
    old_house = residence.house_id
    form = ResidenceForm(request.POST or None, instance=residence, tutors=tutor_choices_for(user),
                         houses=RentalHouse.objects.filter(
                             Q(pk__in=scope_houses(user).values("pk")) | Q(pk=residence.house_id or 0)))
    if user.is_teacher:
        form.fields["tutor"].disabled = True
    if request.method == "POST" and form.is_valid():
        _save_residence(form, residence, old_house)
        audit(user, "Talaba turar joy ma’lumotlari yangilandi", student.full_name)
        messages.success(request, "Turar joy ma’lumotlari saqlandi ✓")
        return redirect("accounts:student_detail", student.pk)
    return render(request, "housing/residence_form.html", {"form": form, "student": student})


@housing_required(User.Role.DEKANAT)
def students_import(request):
    form = ExcelImportForm(request.POST or None, request.FILES or None)
    result = None
    if request.method == "POST" and form.is_valid():
        try:
            result = excel.import_students(form.cleaned_data["file"], request.user.faculty)
        except Exception as exc:  # noqa: BLE001 — foydalanuvchiga tushunarli xabar
            messages.error(request, f"Faylni o‘qib bo‘lmadi: {exc}")
        else:
            audit(request.user, "Excel import: talabalar (turar joy)",
                  f"yangi: {result.created}, yangilangan: {result.updated}")
            if result.credentials:
                request.session["import_credentials"] = {"kind": "students", "rows": result.credentials}
            messages.success(request, f"{result.created} nafar talaba muvaffaqiyatli yuklandi! ✓ "
                                      f"({result.updated} ta yangilandi)")
    return render(request, "housing/import.html", {"form": form, "result": result})


@housing_required()
def import_template(request):
    return FileResponse(excel.import_template(), as_attachment=True, filename="ADTI_talabalar_shablon.xlsx",
                        content_type=XLSX)


# ---------------------------------------------------------------------------
# 4. Xarita
# ---------------------------------------------------------------------------
@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def map_view(request):
    user = request.user
    points = []
    for s in scope_residents(user):
        r = getattr(s, "residence", None)
        if r is None:
            continue
        points.append({
            "id": s.pk, "name": s.full_name, "group": getattr(getattr(s, "student_profile", None), "group_name", ""),
            "lat": r.latitude, "lng": r.longitude, "status": r.status, "status_label": r.get_status_display(),
            "housing": r.housing_type, "housing_label": r.get_housing_type_display(), "address": r.address,
            "tutor": r.tutor.full_name if r.tutor else "—", "phone": s.phone,
            "house": r.house_id, "last": r.last_visited_at.strftime("%d.%m.%Y") if r.last_visited_at else "—",
            "url": reverse("accounts:student_detail", args=[s.pk]),
            "inspect": reverse("housing:inspect", args=[r.house_id]) if r.house_id and not user.is_student else "",
        })
    return render(request, "housing/map.html", {"points_json": points, "count": len(points)})


# ---------------------------------------------------------------------------
# 5. O‘rganish aktlari
# ---------------------------------------------------------------------------
@housing_required()
def acts(request):
    qs = scope_inspections(request.user)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(act_number__icontains=q) | Q(house_address__icontains=q) | Q(student_names__icontains=q)
                       | Q(teacher_name__icontains=q))
    if request.GET.get("rating"):
        qs = qs.filter(rating=request.GET["rating"])
    return render(request, "housing/acts.html", {"page": paginate(request, qs, 24)})


@housing_required()
def act_detail(request, pk):
    act = get_object_or_404(scope_inspections(request.user).prefetch_related("photos", "students"), pk=pk)
    appliances = [(label, (act.appliances or {}).get(key, "soz")) for key, label in APPLIANCES]
    return render(request, "housing/act.html", {"act": act, "appliances": appliances})


# ---------------------------------------------------------------------------
# 6. O‘rganish anketasi
# ---------------------------------------------------------------------------
@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def inspect(request, house_pk=None):
    user = request.user
    allowed = scope_houses(user)
    if house_pk is None:
        house_pk = request.GET.get("house") or (allowed.values_list("pk", flat=True).first())
        if not house_pk:
            messages.warning(request, "Sizga biriktirilgan xonadonlar yo‘q. Avval xonadon qo‘shing.")
            return redirect("housing:houses")
        return redirect("housing:inspect", house_pk)
    house = get_object_or_404(RentalHouse, pk=house_pk)
    if not can_inspect(user, house):
        raise PermissionDenied
    form = InspectionForm(request.POST or None, request.FILES or None, house=house)
    if request.method == "POST":
        if form.is_valid():
            photos = form.cleaned_data.get("photos") or []
            act, task = services.save_inspection(house, user, form.payload(), photos)
            audit(user, "O‘rganish akti tuzildi", f"{act.act_number} — {house}")
            messages.success(request, "Tekshiruv akti muvaffaqiyatli saqlandi! ✓")
            if task:
                messages.warning(request, "Xavfli holat aniqlandi — 3 kunlik muddat bilan avtomatik topshiriq "
                                          "yaratildi.")
            return redirect("housing:act", act.pk)
        messages.error(request, "Anketadagi xatolarni tuzating.")
    residents = services.house_residents(house)
    return render(request, "housing/inspect.html", {
        "form": form, "house": house, "residents": residents,
        "houses": allowed.order_by("code"),
        "history": house.inspections.all()[:5],
    })


# ---------------------------------------------------------------------------
# 7. Aniqlangan muammolar va topshiriqlar
# ---------------------------------------------------------------------------
@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def problems(request):
    user = request.user
    houses_qs = scope_houses(user)
    form = ProblemForm(request.POST or None, request.FILES or None, houses=houses_qs, prefix="p",
                       initial={"responsible_person": user.full_name,
                                "deadline": timezone.localdate() + timedelta(days=7)})
    if request.method == "POST":
        if form.is_valid():
            task = form.save(commit=False)
            task.house_address = task.house.address
            task.student_name = ", ".join(s.full_name for s in services.house_residents(task.house))
            task.created_by = user
            task.save()
            audit(user, "Muammo / topshiriq qo‘shildi", task.title)
            messages.success(request, "Yangi vazifa ro‘yxatga olindi! ✓")
            return redirect("housing:problems")
        messages.error(request, "Formadagi xatolarni tuzating.")
    qs = scope_problems(user)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(house_address__icontains=q) | Q(responsible_person__icontains=q))
    if request.GET.get("status"):
        qs = qs.filter(status=request.GET["status"])
    if request.GET.get("priority"):
        qs = qs.filter(priority=request.GET["priority"])
    base = scope_problems(user)
    return render(request, "housing/problems.html", {
        "problems": qs,
        "form": form,
        "open_modal": request.method == "POST",
        "statuses": ProblemTask.Status.choices,
        "priorities": ProblemTask.Priority.choices,
        "counts": {s: base.filter(status=s).count() for s, _ in ProblemTask.Status.choices},
        "today": timezone.localdate(),
    })


@require_POST
@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA, User.Role.TEACHER)
def problem_status(request, pk):
    task = get_object_or_404(scope_problems(request.user), pk=pk)
    status = request.POST.get("status")
    if status not in dict(ProblemTask.Status.choices):
        raise Http404
    services.set_problem_status(task, status)
    audit(request.user, "Muammo holati yangilandi", f"{task.title}: {task.get_status_display()}")
    messages.success(request, "Muammo holati yangilandi! ✓")
    return redirect(request.POST.get("next") or "housing:problems")


# ---------------------------------------------------------------------------
# 8. Xodimlar va tyutorlar
# ---------------------------------------------------------------------------
@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA)
def tutors(request):
    user = request.user
    qs = scope_tutors(user)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(last_name__icontains=q) | Q(first_name__icontains=q) | Q(username__icontains=q)
                       | Q(department__name__icontains=q))
    qs = qs.annotate(
        tutees_total=Count("tutees", filter=Q(tutees__student__is_active=True), distinct=True),
        tutees_inspected=Count("tutees", filter=Q(tutees__student__is_active=True) & ~Q(
            tutees__status="kuzatilmagan"), distinct=True),
        tutees_red=Count("tutees", filter=Q(tutees__student__is_active=True, tutees__status__in=(
            "xavfli", "qoniqarsiz")), distinct=True),
        acts_count=Count("conducted_inspections", distinct=True),
    ).order_by("last_name")
    rows = list(qs)
    for t in rows:
        t.rate = round(t.tutees_inspected * 100 / t.tutees_total) if t.tutees_total else 0
    return render(request, "housing/tutors.html", {"tutors": rows})


# ---------------------------------------------------------------------------
# 9. Tahliliy hisobotlar
# ---------------------------------------------------------------------------
def _analytics_context(user):
    students = scope_residents(user)
    stats = _status_counts(students)
    faculties = Faculty.objects.filter(pk__in=students.values("faculty")).order_by("name")
    rows = []
    for fac in faculties:
        fs = students.filter(faculty=fac)
        c = _status_counts(fs)
        c["name"] = fac.name
        c["contract"] = fs.filter(residence__rent_contract=True).count()
        rows.append(c)
    departments = []
    if user.is_dekanat or user.is_kafedra:
        for dept in Department.objects.filter(pk__in=students.values("department")).order_by("name"):
            c = _status_counts(students.filter(department=dept))
            c["name"] = dept.name
            departments.append(c)
    housing = dict(students.values_list("residence__housing_type").annotate(c=Count("id")))
    return {
        "stats": stats,
        "faculty_rows": rows,
        "department_rows": departments,
        "housing_rows": [(label, housing.get(v, 0)) for v, label in Residence.HousingType.choices],
        "acts_count": scope_inspections(user).count(),
        "today": timezone.localdate(),
    }


@housing_required(User.Role.RECTOR, User.Role.MODERATOR, User.Role.DEKANAT, User.Role.KAFEDRA)
def analytics(request):
    user = request.user
    if request.GET.get("export") == "xlsx":
        students = scope_residents(user)
        faculties = Faculty.objects.filter(pk__in=students.values("faculty")).order_by("name")
        audit(user, "Vazirlik hisoboti (Excel) yuklandi")
        return FileResponse(
            excel.ministry_report(user, students, scope_inspections(user), faculties), as_attachment=True,
            filename=f"ADTI_Vazirlik_Hisoboti_{timezone.localdate():%Y-%m-%d}.xlsx", content_type=XLSX)
    ctx = _analytics_context(user)
    ctx["charts"] = {
        "status": {"labels": ["Yaxshi", "Qoniqarli", "Xavfli", "Kuzatilmagan"],
                   "data": [ctx["stats"]["good"], ctx["stats"]["sat"], ctx["stats"]["poor"],
                            ctx["stats"]["uninspected"]]},
        "faculty": {"labels": [r["name"] for r in ctx["faculty_rows"]],
                    "data": [r["coverage"] for r in ctx["faculty_rows"]]},
    }
    template = "housing/analytics_print.html" if request.GET.get("print") else "housing/analytics.html"
    return render(request, template, ctx)


# ---------------------------------------------------------------------------
# 10. Talaba: mening turar joyim
# ---------------------------------------------------------------------------
@housing_required()
def my_housing(request):
    user = request.user
    if not user.is_student:
        return redirect("housing:monitoring")
    return redirect(reverse("accounts:student_detail", args=[user.pk]) + "#turar-joy")


def housing_summary_for_student(student):
    """Talaba profilidagi «Turar joy» bo‘limi uchun ma’lumot."""
    residence = Residence.objects.filter(student=student).select_related("house", "tutor").first()
    acts_qs = Inspection.objects.filter(students=student).order_by("-visit_date", "-id")
    problems_qs = ProblemTask.objects.filter(house=residence.house).exclude(
        status=ProblemTask.Status.HAL) if residence and residence.house else ProblemTask.objects.none()
    return {"residence": residence, "acts": acts_qs[:5], "last_act": acts_qs.first(), "problems": problems_qs}


def json_dumps(value):
    return json.dumps(value, ensure_ascii=False)
