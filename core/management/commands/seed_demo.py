"""Platformani sinash uchun yagona demo ma’lumotlar (BMI + ilmiy faoliyat + turar joy monitoringi).

Tuzilma va turar joy ma’lumotlari ANDTI RENT loyihasidagi namunaviy ma’lumotlardan olingan.

    python manage.py seed_demo          # demo ma’lumot qo‘shish
    python manage.py seed_demo --reset  # avval barcha ma’lumotlarni tozalash
"""
import json
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import StudentProfile, TeacherProfile, User
from core.models import AuditLog, Department, Direction, Faculty, Notification
from housing import services as housing_services
from housing.models import Inspection, ProblemTask, RentalHouse, Residence
from research.models import Criterion, Evaluation, EvaluationScore, ScientificWork
from research.services import ensure_default_criteria
from theses import services as thesis_services
from theses.models import Decision, Thesis

PASSWORD = "demo12345"
DATA = json.loads((Path(__file__).parent / "data" / "andti_demo.json").read_text(encoding="utf-8"))

SHORT = {
    "Avtomobilsozlik va transport": "AT",
    "Intellektual boshqaruv va kompyuter tizimlari": "IBKT",
    "Iqtisodiyot va boshqaruv": "IB",
    "Mexanika va kimyo muhandisligi": "MKM",
    "Qurilish muhandisligi va elektroenergetika": "QME",
}

TOPICS = {
    "AT": ["Shahar yo‘lovchi transportida harakat jadvalini optimallashtirish",
           "Avtomobil dvigatelining yonilg‘i sarfini kamaytirish usullarini tadqiq etish",
           "Avtoservis korxonasi faoliyatini raqamlashtirish tizimi",
           "Yuk tashish logistikasida marshrutlarni optimallashtirish modeli"],
    "IBKT": ["Oliy ta’lim muassasasida hujjat aylanishini avtomatlashtiruvchi veb-platforma",
             "Mashinaviy o‘qitish asosida talabalar o‘zlashtirishini bashorat qilish",
             "Kompyuter ko‘rish yordamida ishlab chiqarishda nuqsonlarni aniqlash",
             "Sanoat robotini masofadan boshqarish tizimini ishlab chiqish",
             "Talabalar turar joyini GPS orqali monitoring qilish mobil ilovasi"],
    "IB": ["Raqamli iqtisodiyot sharoitida kichik biznesning elektron tijoratga o‘tishi",
           "Korxonada boshqaruv hisobini avtomatlashtirish",
           "Hududiy iqtisodiy rivojlanishni ekonometrik modellashtirish"],
    "MKM": ["Mashinasozlikda detallarga ishlov berish texnologiyasini takomillashtirish",
            "Kompozit materiallarning mexanik xossalarini tadqiq etish",
            "Ishlab chiqarishda mehnat muhofazasi tizimini raqamlashtirish"],
    "QME": ["Quyosh elektr stansiyasining samaradorligini oshirish",
            "Elektr tarmoqlarida yo‘qotishlarni kamaytirish usullari",
            "Kichik GESlar uchun gidrotexnik inshoot loyihasi"],
}

WORKS = [
    ("Ta’lim jarayonida sun’iy intellekt vositalaridan foydalanish istiqbollari", "article", "oak",
     "“Muhammad al-Xorazmiy avlodlari” ilmiy jurnali"),
    ("Veb-ilovalarda foydalanuvchi tajribasini baholash usullari", "thesis", "republic",
     "Respublika ilmiy-amaliy konferensiyasi"),
    ("Deep learning approaches for defect detection in manufacturing", "article", "scopus",
     "AIP Conference Proceedings"),
    ("Talabalar turar joyini raqamli monitoring qilish tizimi", "patent", "republic",
     "Intellektual mulk agentligi (DGU)"),
    ("Transport logistikasida marshrutlarni optimallashtirish", "article", "oak", "“Transport” ilmiy jurnali"),
    ("Kichik biznesda elektron tijoratni rivojlantirish omillari", "thesis", "republic",
     "Yosh olimlar konferensiyasi"),
    ("IoT-based smart energy monitoring for households", "article", "international",
     "International Journal of Advanced Research"),
]

FIRST_M = ["Akmal", "Jasur", "Bekzod", "Sardor", "Otabek", "Diyorbek", "Javohir", "Shohruh", "Azizbek", "Behruz"]
FIRST_F = ["Dilnoza", "Madina", "Nilufar", "Sevara", "Zarina", "Gulnoza", "Kamola", "Malika"]
LAST = ["Karimov", "Rahimov", "Toshpulatov", "Yusupov", "Nazarov", "Ergashev", "Sobirov", "Qodirov", "Mirzayev",
        "Xolmatov", "Hasanov", "Ismoilov", "Usmonov", "Normatov", "Tursunov", "Haydarov"]
FATHERS = ["Bahodir", "Anvar", "Olim", "Rustam", "Shavkat", "Ilhom", "Farhod", "Komil"]


def split_name(full):
    for prefix in ("Prof. ", "Dots. "):
        full = full.replace(prefix, "")
    full = full.split(" (")[0].strip()
    parts = full.split()
    return parts[0], parts[1] if len(parts) > 1 else "", " ".join(parts[2:])


class Command(BaseCommand):
    help = "Yagona demo ma’lumotlar (BMI, ilmiy ishlar, turar joy monitoringi)"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Avval mavjud ma’lumotlarni o‘chirish")

    @transaction.atomic
    def handle(self, *args, **opts):
        random.seed(2026)
        if opts["reset"]:
            for model in (ProblemTask, Inspection, Residence, RentalHouse, EvaluationScore, Evaluation,
                          ScientificWork, Thesis, Notification, AuditLog, StudentProfile, TeacherProfile,
                          Direction, Department, Faculty):
                model.objects.all().delete()
            User.objects.all().delete()
        ensure_default_criteria()
        self.used = set()

        # 1. Tuzilma
        faculties, departments, directions = {}, {}, {}
        for f_name in DATA["faculties"]:
            faculties[f_name], _ = Faculty.objects.get_or_create(name=f_name, defaults={"short_name": SHORT[f_name]})
            for d_name in DATA["departments"][f_name]:
                dept, _ = Department.objects.get_or_create(faculty=faculties[f_name], name=d_name)
                departments[d_name] = dept
                for i, sp in enumerate(DATA["specialties"].get(d_name, []), start=1):
                    directions[sp], _ = Direction.objects.get_or_create(
                        faculty=faculties[f_name], name=sp,
                        defaults={"department": dept, "code": f"60{list(faculties).index(f_name) + 1}{i:02d}"})

        # 2. Rahbariyat va xodimlar (ANDTI RENT loginlari)
        admin = self._user("admin", User.Role.ADMIN, "Tizim", "Administrator", superuser=True)
        sifat = self._user("sifat", User.Role.SIFAT, "Ergasheva", "Gulnora", "Akramovna")
        role_map = {"rector": User.Role.RECTOR, "moderator": User.Role.MODERATOR, "dean": User.Role.DEKANAT,
                    "department_head": User.Role.KAFEDRA, "teacher": User.Role.TEACHER}
        by_old_id, deans, heads, teachers = {}, {}, {}, {}
        for u in DATA["users"]:
            last, first, middle = split_name(u["name"])
            fac = faculties.get(u.get("faculty") or "")
            dept = departments.get(u.get("department") or "")
            user = self._user(u["login"], role_map[u["role"]], last, first, middle, faculty=fac, department=dept,
                              phone=u.get("phone", ""))
            by_old_id[u["id"]] = user
            if u["role"] == "dean":
                deans[fac.name] = user
            elif u["role"] == "department_head":
                heads[dept.name] = user
            elif u["role"] == "teacher":
                TeacherProfile.objects.update_or_create(user=user, defaults={
                    "position": random.choice(["Dotsent", "Katta o‘qituvchi", "Assistent"]),
                    "degree": random.choice(["PhD", "", "PhD"]), "specialty": u.get("specialty") or "",
                    "max_students": 8})
                teachers.setdefault(dept.name, []).append(user)

        # 3. Ijara xonadonlari
        houses = {}
        for h in DATA["houses"]:
            resp = by_old_id.get(h["responsibleEmployeeId"])
            houses[h["id"]] = RentalHouse.objects.create(
                code=h["code"], district=h["district"], neighborhood=h["neighborhood"], address=h["address"],
                landlord_name=h["landlordName"], landlord_phone=h["landlordPhone"], house_type=h["houseType"],
                total_area=h["totalArea"], living_area=h["livingArea"], rooms_count=h["roomsCount"],
                bedrooms_count=h["bedroomsCount"], monthly_rent=h["monthlyRent"], rent_contract=h["rentContract"],
                latitude=h["latitude"], longitude=h["longitude"], responsible=resp,
                responsible_name=resp.full_name if resp else h["responsibleEmployeeName"])

        # 4. Talabalar (ANDTI RENT ro‘yxati) + turar joy ma’lumotlari
        students = []
        target_status = {}
        for s in DATA["students"]:
            last, first, middle = split_name(s["fullName"])
            fac, dept = faculties[s["faculty"]], departments.get(s.get("department") or "")
            user = self._user(s["studentIdNumber"], User.Role.STUDENT, last, first, middle, faculty=fac,
                              department=dept, phone=s.get("phone", ""))
            StudentProfile.objects.update_or_create(user=user, defaults={
                "student_id": s["studentIdNumber"], "direction": directions.get(s.get("specialty")),
                "course": s["course"], "group_name": s["group"]})
            self._residence(user, s, houses, by_old_id)
            target_status[user.pk] = s["status"]
            students.append(user)

        # Bitiruvchi (4-kurs) talabalar — BMI va turar joy uchun qo‘shimcha
        sid = 25000
        house_list = list(houses.values())
        for dept_name, tlist in teachers.items():
            dept = departments[dept_name]
            short = SHORT[dept.faculty.name]
            for k in range(3):
                sid += 1
                female = k == 1
                last, first, middle = self._name(female)
                user = self._user(f"ADTI-{sid}", User.Role.STUDENT, last, first, middle, faculty=dept.faculty,
                                  department=dept, phone=f"+998 9{random.randint(0, 9)} {random.randint(100, 999)} "
                                                         f"{random.randint(10, 99)} {random.randint(10, 99)}")
                sp = random.choice(DATA["specialties"].get(dept_name, [None]))
                StudentProfile.objects.update_or_create(user=user, defaults={
                    "student_id": f"ADTI-{sid}", "direction": directions.get(sp), "course": 4,
                    "group_name": f"4{k + 1}1-22 {short}"})
                kind = random.choice(["ijara", "ijara", "ttj", "qarindosh"])
                house = random.choice(house_list) if kind == "ijara" else None
                r = Residence.objects.get(student=user)
                r.housing_type, r.house, r.tutor = kind, house, tlist[0]
                r.gender = "ayol" if female else "erkak"
                r.address = house.address if house else ("ADTI 1-sonli TTJ" if kind == "ttj" else
                                                          "Andijon shahar, Navoiy ko‘chasi")
                r.district = "Andijon shahar"
                if house:
                    r.latitude, r.longitude = house.latitude, house.longitude
                else:
                    r.latitude = round(40.7821 + random.uniform(-0.015, 0.015), 4)
                    r.longitude = round(72.3442 + random.uniform(-0.015, 0.015), 4)
                r.save()
                students.append(user)

        # 5. Turar joyni o‘rganish aktlari (100 ballik formula orqali)
        today = timezone.localdate()
        for code, house in houses.items():
            mock_rating = next((h["rating"] for h in DATA["houses"] if h["id"] == code), "kuzatilmagan")
            if mock_rating == "kuzatilmagan":
                continue
            inspector = house.responsible or by_old_id["usr-teacher-1"]
            data = self._inspection_data(house, mock_rating)
            act, _ = housing_services.save_inspection(house, inspector, data)
            visit = next((h["lastVisitedAt"] for h in DATA["houses"] if h["id"] == code), None)
            if visit:
                d = date.fromisoformat(visit)
                Inspection.objects.filter(pk=act.pk).update(visit_date=d)
                RentalHouse.objects.filter(pk=house.pk).update(last_visited_at=d)
                Residence.objects.filter(house=house).update(last_visited_at=d)
        # Xonadonsiz talabalar (TTJ, o‘z uyi) — ANDTI RENT’dagi holatlari
        for user in students:
            r = Residence.objects.get(student=user)
            if not r.house_id and user.pk in target_status and target_status[user.pk] != "kuzatilmagan":
                r.status = target_status[user.pk]
                r.last_visited_at = today - timedelta(days=random.randint(5, 20))
                r.save(update_fields=["status", "last_visited_at"])
        for p in DATA["problems"]:
            house = houses[p["houseId"]]
            ProblemTask.objects.create(
                house=house, house_address=p["houseAddress"], student_name=p.get("studentName", ""),
                title=p["title"], description=p["description"], responsible_person=p["responsiblePerson"],
                deadline=date.fromisoformat(p["deadline"]), priority=p["priority"], status=p["status"])

        # 6. BMI mavzulari (4-kurs talabalar) — turli holatlarda
        for i, student in enumerate(s for s in students if s.student_profile.course == 4):
            dept = student.department
            tlist = teachers.get(dept.name) if dept else None
            if not tlist:
                continue
            kafedra, dekanat = heads[dept.name], deans[dept.faculty.name]
            topics = TOPICS[SHORT[dept.faculty.name]]
            thesis = Thesis.objects.create(student=student, topic=topics[i % len(topics)], department=dept,
                                           supervisor=tlist[i % len(tlist)], created_by=kafedra)
            thesis_services._log(thesis, kafedra, "Mavzu va ilmiy rahbar biriktirildi")
            stage = i % 5
            if stage == 0:
                continue
            thesis_services.send_for_approval(thesis, kafedra)
            if stage == 1:
                continue
            if stage == 4:
                thesis_services.decide(thesis, dekanat, Decision.RETURNED,
                                       "Mavzu nomini aniqlashtiring va yo‘nalish standartiga moslang.")
                continue
            thesis_services.decide(thesis, dekanat, Decision.APPROVED, "")
            thesis_services.decide(thesis, sifat, Decision.APPROVED, "")

        # 7. Ilmiy ishlar: talaba yuklaydi → ilmiy rahbar tasdiqlaydi → 3 tomon baholaydi
        criteria = list(Criterion.objects.filter(is_active=True))
        now = timezone.now()
        n = 0
        for dept_name, tlist in teachers.items():
            dept = departments[dept_name]
            for teacher in tlist:
                authors = list(User.objects.filter(thesis__supervisor=teacher)) or \
                    list(User.objects.filter(residence__tutor=teacher)[:2])
                if not authors:
                    continue
                for k in range(random.randint(2, 3)):
                    n += 1
                    title, wtype, level, pub = random.choice(WORKS)
                    student = authors[k % len(authors)]
                    submitted = now - timedelta(days=random.randint(5, 300))
                    work = ScientificWork(
                        teacher=teacher, submitted_by=student, title=title, work_type=wtype, level=level,
                        publication=pub, publication_date=date.today() - timedelta(days=random.randint(10, 300)),
                        annotation="Ishda mavzuning dolzarbligi asoslab berilgan va amaliy tavsiyalar ishlab chiqilgan.")
                    work.file.save(f"demo_{student.username}_{k}.pdf", ContentFile(b"%PDF-1.4\n% demo\n"), save=False)
                    work.save()
                    ScientificWork.objects.filter(pk=work.pk).update(submitted_at=submitted)
                    work.students.add(student)
                    stage = n % 5
                    if stage == 0:
                        continue  # ilmiy rahbar tasdig‘ida
                    work.status = ScientificWork.Status.PENDING
                    work.teacher_confirmed_at = submitted + timedelta(days=1)
                    work.save(update_fields=["status", "teacher_confirmed_at"])
                    if stage == 1:
                        continue  # baholashda
                    base = {"scopus": .9, "international": .8, "oak": .75, "republic": .65, "local": .55}[level]
                    for role, user in (("kafedra", heads[dept_name]), ("dekanat", deans[dept.faculty.name]),
                                       ("sifat", sifat)):
                        ev = Evaluation.objects.create(work=work, role=role, evaluator=user)
                        total = Decimal("0")
                        for c in criteria:
                            score = Decimal(str(round(c.max_score * min(1, base + random.uniform(-.1, .1)) * 2) / 2))
                            EvaluationScore.objects.create(evaluation=ev, criterion=c, score=score)
                            total += score
                        ev.total = total
                        ev.save()
                    work.recompute()

        # Demo: usto_jasur ning tasdig‘ini kutayotgan talaba tezisi
        jasur, gulnoza = User.objects.filter(username="usto_jasur").first(), User.objects.filter(
            username="ADTI-25002").first()
        if jasur and gulnoza:
            work = ScientificWork(teacher=jasur, submitted_by=gulnoza, work_type="thesis", level="republic",
                                  title="Talabalar turar joyini GPS orqali monitoring qilishning dasturiy yechimi",
                                  publication="Respublika ilmiy-amaliy konferensiyasi to‘plami",
                                  publication_date=date.today() - timedelta(days=12))
            work.file.save("demo_tezis.pdf", ContentFile(b"%PDF-1.4\n% demo\n"), save=False)
            work.save()
            work.students.add(gulnoza)
            from research import services as research_services

            research_services.log(work, gulnoza, "Talaba yukladi va tasdiqqa yubordi")

        Notification.objects.filter(user__role=User.Role.STUDENT).update(is_read=True)
        AuditLog.objects.create(user=admin, action="Demo ma’lumotlar yaratildi")
        self.stdout.write(self.style.SUCCESS("Demo ma’lumotlar tayyor. Barcha hisoblar paroli: " + PASSWORD))
        for login, role in [("admin", "administrator"), ("rektor", "rektor (barcha modullar, kuzatuv)"),
                            ("moderator", "moderator — turar joy nazorati"), ("sifat", "ta’lim sifati bo‘limi"),
                            ("dekan_ibkt", "IBKT fakulteti dekanati"), ("mudir_it", "Axborot texnologiyalari kafedrasi"),
                            ("usto_jasur", "o‘qituvchi: ilmiy rahbar + tyutor"),
                            ("ADTI-25001", "4-kurs talaba: BMI + ilmiy ishlar + turar joy"),
                            ("ADTI-21014", "talaba (turar joy)")]:
            self.stdout.write(f"  {login:<12} — {role}")

    # --- yordamchilar --------------------------------------------------
    def _residence(self, user, s, houses, by_old_id):
        r = Residence.objects.get(student=user)
        r.gender = s.get("gender") or ""
        r.permanent_address = s.get("permanentAddress", "")
        r.address = s.get("address", "")
        r.district = s.get("district", "")
        r.housing_type = s.get("housingType", "ijara")
        r.house = houses.get(s.get("houseId") or "")
        r.tutor = by_old_id.get(s.get("teacherId"))
        r.move_in_date = date.fromisoformat(s["moveInDate"]) if s.get("moveInDate") else None
        r.rent_contract = bool(s.get("rentContract"))
        r.landlord_name = s.get("landlordName") or ""
        r.landlord_phone = s.get("landlordPhone") or ""
        r.monthly_rent = s.get("monthlyRent")
        r.latitude, r.longitude = s["latitude"], s["longitude"]
        r.save()

    def _inspection_data(self, house, rating):
        data = {
            "heating_system": "tabiiy_gaz", "gas_type": "tabiiy_gaz", "electricity": True,
            "drinking_water": "markaziy", "hot_water": True, "sewerage": "markaziy", "internet": "wifi",
            "bathroom": True, "toilet": "ichki", "total_area": house.total_area, "living_area": house.living_area,
            "rooms_count": house.rooms_count, "bedrooms_count": house.bedrooms_count,
            "total_residents": max(1, house.residents.count()), "cleanliness": "alo", "kitchen_cleanliness": "alo",
            "bathroom_condition": "alo", "waste_management": True, "ventilation": True, "natural_light": True,
            "mold_or_humidity": False, "gas_appliance_safety": True, "electrical_wiring_safety": True,
            "heating_safety": True, "fire_safety": True, "door_window_condition": True, "emergency_exit": True,
            "gas_detector": True, "appliances": {}, "latitude": house.latitude, "longitude": house.longitude,
            "gps_verified": True, "inspector_name": "Katta leytenant M. Ergashev", "notes": "",
            "assigned_measures": "",
        }
        if rating == "qoniqarli":
            data.update(cleanliness="yaxshi", kitchen_cleanliness="yaxshi", hot_water=False, gas_detector=False,
                        appliances={"ac": "yoq", "tv": "yoq", "vacuum": "yoq", "washingMachine": "nosoz"},
                        notes="Is gazi detektori o‘rnatish va oshxona tozaligini yaxshilash tavsiya etildi.")
        elif rating == "xavfli":
            data.update(heating_system="qolbola", heating_safety=False, gas_detector=False,
                        cleanliness="qoniqarsiz", notes="Xonadonda nosoz qo‘lbola pech aniqlangan, is gazi "
                                                         "datchigi yo‘q.")
        return data

    def _name(self, female=False):
        for _ in range(100):
            last = random.choice(LAST) + ("a" if female else "")
            first = random.choice(FIRST_F if female else FIRST_M)
            father = random.choice(FATHERS)
            if (last, first) not in self.used:
                self.used.add((last, first))
                return last, first, father + (" qizi" if female else " o‘g‘li")
        return last, first, father

    def _user(self, username, role, last, first, middle="", faculty=None, department=None, superuser=False,
              phone=""):
        user, _ = User.objects.get_or_create(username=username, defaults={"role": role})
        user.role = role
        user.last_name, user.first_name, user.middle_name = last, first, middle
        user.faculty, user.department = faculty, department
        user.phone = phone or user.phone
        user.is_staff = user.is_superuser = superuser
        user.must_change_password = False
        user.set_password(PASSWORD)
        user.save()
        return user
