"""Excel import / eksport (ANDTI RENT excelExport.ts va ExcelImportModal.tsx ekvivalenti)."""
import io

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from accounts.models import StudentProfile, User
from accounts.services import ImportResult, find_department, generate_password
from core.models import Direction
from core.word_import import norm_key, normalize, split_full_name

from .models import Residence

STATUS_LABELS = {
    "yaxshi": "✅ Yaxshi", "qoniqarli": "🟡 Qoniqarli", "ogohlantirish": "⚠️ Ogohlantirish",
    "xavfli": "🔴 Xavfli", "qoniqarsiz": "🔴 Qoniqarsiz", "kuzatilmagan": "⚪ Ko‘rilmagan",
}
HOUSING_SHORT = {"ijara": "Ijara xonadon", "ttj": "TTJ", "qarindosh": "Qarindoshnikida", "uy": "O‘z uyi"}
HEAD_FILL = PatternFill("solid", fgColor="0B2E59")


def _title_rows(ws, lines, width):
    for i, line in enumerate(lines, start=1):
        ws.append([line])
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=width)
        ws.cell(row=i, column=1).font = Font(bold=True, size=13 if i == 1 else 11)
        ws.cell(row=i, column=1).alignment = Alignment(horizontal="center")
    ws.append([])


def _header(ws, headers):
    ws.append(headers)
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _bytes(wb):
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _row(s):
    r = getattr(s, "residence", None)
    p = getattr(s, "student_profile", None)
    return r, p


def export_students(students):
    wb = Workbook()
    ws = wb.active
    ws.title = "Talabalar"
    students = list(students)
    _title_rows(ws, [
        settings.UNIVERSITY_NAME.upper(),
        "Ijarada va talabalar turar joylarida yashovchi talabalar reyestri",
        f"Sana: {timezone.localdate():%d.%m.%Y}  |  Jami talabalar: {len(students)} nafar",
    ], 15)
    _header(ws, ["#", "F.I.Sh (Talaba)", "Talaba ID", "Fakultet", "Kafedra", "Guruh", "Kurs", "Telefon",
                 "Turar joy toifasi", "Andijondagi manzili", "Tuman / MFY", "Ijara shartnomasi", "Mas’ul tyutor",
                 "Holati / Reyting", "Oxirgi o‘rganilgan sana"])
    for i, s in enumerate(students, start=1):
        r, p = _row(s)
        ws.append([
            i, s.full_name, p.student_id if p else "", s.faculty.name if s.faculty else "",
            s.department.name if s.department else "", p.group_name if p else "", p.course if p else "", s.phone,
            HOUSING_SHORT.get(r.housing_type, "") if r else "", r.address if r else "", r.district if r else "",
            ("Soliqdan o‘tgan" if r.rent_contract else "Shartnomasiz") if r else "",
            r.tutor.full_name if r and r.tutor else "", STATUS_LABELS.get(r.status if r else "kuzatilmagan"),
            r.last_visited_at.strftime("%d.%m.%Y") if r and r.last_visited_at else "Ko‘rilmagan",
        ])
    _widths(ws, [5, 34, 14, 32, 32, 12, 6, 18, 16, 38, 18, 16, 28, 16, 16])
    return _bytes(wb)


def ministry_report(user, students, inspections, faculties):
    """Vazirlik va rektorat uchun to‘liq 4 varaqli hisobot."""
    students = list(students)
    wb = Workbook()
    today = timezone.localdate()

    ws1 = wb.active
    ws1.title = "Umumiy xulosa"
    _title_rows(ws1, [
        settings.UNIVERSITY_NAME.upper(),
        "Talabalar turar joyi monitoringi — Rasmiy yig‘ma hisobot",
        f"Hisobot sanasi: {today:%d.%m.%Y}   |   Mas’ul: {user.full_name} ({user.get_role_display()})",
    ], 8)
    _header(ws1, ["Fakultet nomi", "Jami talabalar", "O‘rganilgan", "Qamrov %", "Yaxshi (yashil)",
                  "Qoniqarli (sariq)", "Xavfli (qizil)", "Ijara shartnomali"])
    totals = [0] * 6
    for fac in faculties:
        fs = [s for s in students if s.faculty_id == fac.pk]
        rs = [s.residence for s in fs if hasattr(s, "residence")]
        insp = sum(1 for r in rs if r.status != "kuzatilmagan")
        green = sum(1 for r in rs if r.status == "yaxshi")
        yellow = sum(1 for r in rs if r.status in ("qoniqarli", "ogohlantirish"))
        red = sum(1 for r in rs if r.status in ("xavfli", "qoniqarsiz"))
        contract = sum(1 for r in rs if r.rent_contract)
        pct = round(insp * 100 / len(fs)) if fs else 0
        ws1.append([fac.name, len(fs), insp, f"{pct}%", green, yellow, red, contract])
        for i, v in enumerate([len(fs), insp, green, yellow, red, contract]):
            totals[i] += v
    gpct = round(totals[1] * 100 / totals[0]) if totals[0] else 0
    ws1.append(["JAMI INSTITUT BO‘YICHA", totals[0], totals[1], f"{gpct}%", totals[2], totals[3], totals[4],
                totals[5]])
    for cell in ws1[ws1.max_row]:
        cell.font = Font(bold=True)
    _widths(ws1, [40, 16, 14, 12, 16, 20, 16, 18])

    ws2 = wb.create_sheet("Barcha talabalar")
    _title_rows(ws2, [f"{settings.UNIVERSITY_NAME.upper()} — Talabalar reyestri"], 15)
    _header(ws2, ["#", "FISh", "Talaba ID", "Fakultet", "Kafedra", "Guruh", "Kurs", "Telefon", "Uy turi",
                  "Andijondagi manzil", "Tuman", "Mas’ul tyutor", "Shartnoma", "Holati", "Oxirgi tekshiruv"])
    for i, s in enumerate(students, start=1):
        r, p = _row(s)
        ws2.append([
            i, s.full_name, p.student_id if p else "", s.faculty.name if s.faculty else "",
            s.department.name if s.department else "", p.group_name if p else "", p.course if p else "", s.phone,
            HOUSING_SHORT.get(r.housing_type, "") if r else "", r.address if r else "", r.district if r else "",
            r.tutor.full_name if r and r.tutor else "", ("Ha" if r.rent_contract else "Yo‘q") if r else "",
            STATUS_LABELS.get(r.status if r else "kuzatilmagan"),
            r.last_visited_at.strftime("%d.%m.%Y") if r and r.last_visited_at else "Ko‘rilmagan",
        ])
    _widths(ws2, [5, 32, 14, 30, 30, 12, 6, 18, 14, 36, 18, 28, 10, 16, 16])

    ws3 = wb.create_sheet("Tekshiruv aktlari")
    _title_rows(ws3, [f"{settings.UNIVERSITY_NAME.upper()} — Tekshiruv aktlari"], 14)
    _header(ws3, ["#", "Akt raqami", "Tekshiruv sanasi", "Manzil", "MFY", "Mas’ul inspektor", "Talabalar",
                  "Yashash sharoiti", "Isitish", "Sanitariya", "Jihozlar", "Jami ball", "Reyting", "Izoh"])
    for i, a in enumerate(inspections, start=1):
        ws3.append([i, a.act_number, a.visit_date.strftime("%d.%m.%Y"), a.house_address, a.neighborhood,
                    a.teacher_name, a.student_names, a.score_living, a.score_heating, a.score_sanitation,
                    a.score_appliances, a.total_score, a.get_rating_display(), a.notes])
    _widths(ws3, [5, 16, 14, 36, 18, 26, 36, 12, 10, 12, 10, 10, 12, 40])

    ws4 = wb.create_sheet("Xavfli xonadonlar")
    danger = [s for s in students if hasattr(s, "residence") and s.residence.status in
              ("xavfli", "ogohlantirish", "qoniqarsiz")]
    _title_rows(ws4, ["TEZKOR NAZORAT TALABALAR RO‘YXATI — Xavfli va Ogohlantirish holatlari",
                      f"Hisobot sanasi: {today:%d.%m.%Y}   |   Jami: {len(danger)} ta talaba"], 10)
    _header(ws4, ["#", "FISh", "Guruh", "Fakultet", "Manzil", "Tuman", "Telefon", "Mas’ul tyutor", "Holati",
                  "Oxirgi tashrif"])
    for i, s in enumerate(danger, start=1):
        r, p = _row(s)
        ws4.append([i, s.full_name, p.group_name if p else "", s.faculty.name if s.faculty else "", r.address,
                    r.district, s.phone, r.tutor.full_name if r.tutor else "",
                    "🔴 XAVFLI" if r.status != "ogohlantirish" else "⚠️ OGOHLANTIRISH",
                    r.last_visited_at.strftime("%d.%m.%Y") if r.last_visited_at else "Ko‘rilmagan"])
    _widths(ws4, [5, 32, 12, 30, 36, 18, 18, 28, 18, 14])
    return _bytes(wb)


def import_template():
    wb = Workbook()
    ws = wb.active
    ws.title = "Talabalar"
    _header(ws, ["F.I.Sh (Talaba)", "Talaba ID", "Guruh", "Telefon", "Kafedra", "Yo‘nalish", "Kurs",
                 "Andijondagi manzili", "Tuman", "Turar joy toifasi"])
    ws.append(["Sobirov Jamshid Rustam o‘g‘li", "ADTI-21045", "210-21 AT", "+998 90 123 45 67",
               "Axborot texnologiyalari kafedrasi", "Axborot tizimlari va texnologiyalari", 3,
               "Andijon sh., Boburshoh ko‘chasi 14-uy", "Andijon shahar", "ijara"])
    ws.append(["Karimova Dilnoza Bahodir qizi", "", "105-22 AV", "+998 91 987 65 43",
               "Avtomobilsozlik va transport kafedrasi", "Transport logistikasi", 2,
               "Andijon sh., Universitet ko‘chasi 8-uy", "Andijon shahar", "ttj"])
    _widths(ws, [34, 14, 12, 18, 34, 34, 6, 36, 18, 16])
    return _bytes(wb)


def _find(row, terms):
    for key, value in row.items():
        if any(t in norm_key(key) for t in terms):
            return normalize(str(value if value is not None else ""))
    return ""


@transaction.atomic
def import_students(file_obj, faculty):
    """Dekanat: Excel’dan talabalarni turar joy ma’lumotlari bilan yuklash.

    Talaba ID ustuni bo‘lmasa, ANDTI RENT’dagidek «ADTI-xxxxx» ko‘rinishida avtomatik beriladi.
    """
    result = ImportResult()
    wb = load_workbook(file_obj, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    header_idx = next((i for i, r in enumerate(rows) if r and any(
        c and any(t in norm_key(str(c)) for t in ("fish", "f.i.sh", "familiya")) for c in r)), None)
    if header_idx is None:
        raise ValueError("Sarlavha qatori topilmadi. Namuna shablondan foydalaning.")
    headers = [str(c or "") for c in rows[header_idx]]
    for n, raw in enumerate(rows[header_idx + 1:], start=header_idx + 2):
        row = dict(zip(headers, raw))
        full_name = _find(row, ["fish", "f.i.sh", "familiya", "talaba (", "name"])
        if not full_name or len(full_name) < 5:
            if any(v for v in raw if v):
                result.errors.append((n, "F.I.Sh to‘liq emas"))
            continue
        sid = _find(row, ["talaba id", "hemis", "id raqam"]).replace(" ", "")
        profile = StudentProfile.objects.filter(student_id=sid).select_related("user").first() if sid else None
        if profile is None:
            last, first, middle = split_full_name(full_name)
            existing = User.objects.filter(role=User.Role.STUDENT, faculty=faculty, last_name__iexact=last,
                                           first_name__iexact=first).first()
            profile = getattr(existing, "student_profile", None) if existing else None
        is_new = profile is None
        department = find_department(_find(row, ["kafedra", "department"]), faculty)
        if is_new:
            if not sid:
                import random

                sid = f"ADTI-{random.randint(10000, 99999)}"
                while StudentProfile.objects.filter(student_id=sid).exists():
                    sid = f"ADTI-{random.randint(10000, 99999)}"
            if User.objects.filter(username=sid).exists():
                result.errors.append((n, f"«{sid}» logini band"))
                continue
            last, first, middle = split_full_name(full_name)
            user = User(username=sid, role=User.Role.STUDENT, last_name=last, first_name=first,
                        middle_name=middle, faculty=faculty, department=department)
            password = generate_password()
            user.set_password(password)
            user.must_change_password = True
            user.phone = _find(row, ["telefon", "tel", "phone"])
            user.save()
            profile = StudentProfile(user=user, student_id=sid)
            result.credentials.append({"name": full_name, "username": sid, "password": password})
        user = profile.user
        if department and not user.department_id:
            user.department = department
            user.save(update_fields=["department"])
        dname = _find(row, ["yo'nalish", "yonalish", "mutaxassislik", "specialty"])
        if dname:
            direction = Direction.objects.filter(faculty=faculty, name__iexact=dname).first() or \
                Direction.objects.create(faculty=faculty, name=dname, department=department)
            profile.direction = direction
        group = _find(row, ["guruh", "group"])
        if group:
            profile.group_name = group
        course = _find(row, ["kurs", "course"])
        if course[:1].isdigit():
            profile.course = min(max(int(course[:1]), 1), 6)
        profile.save()

        residence, _ = Residence.objects.get_or_create(student=user)
        housing = _find(row, ["toifa", "turar joy", "housing"]).lower()
        residence.housing_type = ("ttj" if "ttj" in housing else "qarindosh" if "qarindosh" in housing
                                  else "uy" if "uy" in housing else "ijara")
        residence.address = _find(row, ["manzil", "address"]) or residence.address or "Andijon shahar"
        residence.district = _find(row, ["tuman", "district"]) or residence.district
        residence.save()
        if is_new:
            result.created += 1
        else:
            result.updated += 1
    return result
