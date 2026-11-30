import io

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from docx import Document
from openpyxl import Workbook

from accounts.models import User
from housing import scoring
from housing.models import Inspection, ProblemTask, RentalHouse, Residence
from research.models import Criterion, ScientificWork
from theses.models import Thesis

IT_DEPT = "Axborot texnologiyalari kafedrasi"


def make_docx(headers, rows):
    doc = Document()
    table = doc.add_table(rows=1, cols=len(headers))
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    for row in rows:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = v
    buf = io.BytesIO()
    doc.save(buf)
    return SimpleUploadedFile("data.docx", buf.getvalue())


def png_bytes():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (2000, 1500), "#336699").save(buf, "PNG")
    return buf.getvalue()


INSPECTION_POST = {
    "heating_system": "tabiiy_gaz", "gas_type": "tabiiy_gaz", "electricity": "on", "drinking_water": "markaziy",
    "hot_water": "on", "sewerage": "markaziy", "internet": "wifi", "bathroom": "on", "toilet": "ichki",
    "total_area": "72", "living_area": "48", "rooms_count": "3", "bedrooms_count": "2", "total_residents": "2",
    "cleanliness": "alo", "kitchen_cleanliness": "alo", "bathroom_condition": "alo", "waste_management": "on",
    "ventilation": "on", "natural_light": "on", "gas_appliance_safety": "on", "electrical_wiring_safety": "on",
    "heating_safety": "on", "fire_safety": "on", "door_window_condition": "on", "emergency_exit": "on",
    "gas_detector": "on", "latitude": "40.7852", "longitude": "72.3489", "gps_verified": "True",
    "inspector_name": "", "notes": "", "assigned_measures": "",
    **{f"app_{k}": "soz" for k, _ in scoring.APPLIANCES},
}


class PlatformTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0, stdout=io.StringIO())

    def setUp(self):
        cache.clear()

    def login(self, username):
        self.client.force_login(User.objects.get(username=username))

    def test_pages_render_for_every_role(self):
        thesis = Thesis.objects.filter(status=Thesis.Status.APPROVED, department__name=IT_DEPT).first()
        work = ScientificWork.objects.filter(teacher__department__name=IT_DEPT).first()
        teacher = User.objects.get(username="usto_jasur")
        student = thesis.student
        house = RentalHouse.objects.get(code="XON-01")
        act = Inspection.objects.filter(house=house).first()
        common = [reverse("core:dashboard"), reverse("accounts:my_profile"), reverse("core:notifications"),
                  reverse("accounts:password_change")]
        bmi = [reverse("core:bmi"), reverse("research:list"), reverse("core:statistics"), reverse("accounts:teacher_list"),
               reverse("accounts:student_list"), reverse("accounts:student_list") + "?export=xlsx",
               reverse("theses:list"), reverse("theses:detail", args=[thesis.pk]),
               reverse("theses:document", args=[thesis.pk]), reverse("theses:export") + "?format=docx",
               reverse("theses:export") + "?format=xlsx", reverse("research:detail", args=[work.pk]),
               reverse("accounts:teacher_detail", args=[teacher.pk]),
               reverse("accounts:teacher_report", args=[teacher.pk]),
               reverse("accounts:student_detail", args=[student.pk])]
        housing = [reverse("housing:monitoring"), reverse("housing:houses"), reverse("housing:students"),
                   reverse("housing:students") + "?export=xlsx&status=problems&gender=ayol",
                   reverse("housing:map"), reverse("housing:acts"), reverse("housing:act", args=[act.pk]),
                   reverse("housing:problems"), reverse("housing:inspect", args=[house.pk])]
        boss = [reverse("housing:tutors"), reverse("housing:analytics"),
                reverse("housing:analytics") + "?export=xlsx", reverse("housing:analytics") + "?print=1"]
        pages = {
            "admin": common + bmi + housing + boss + [reverse("core:structure"), reverse("core:staff")],
            "rektor": common + bmi + housing + boss,
            "moderator": common + housing + boss,
            "sifat": common + bmi + [reverse("research:criteria"), reverse("core:audit")],
            "dekan_ibkt": common + bmi + housing + boss + [reverse("accounts:student_import"),
                                                           reverse("housing:students_import"),
                                                           reverse("housing:student_create"),
                                                           reverse("accounts:teacher_create")],
            "mudir_it": common + bmi + housing + boss + [reverse("accounts:teacher_import"), reverse("theses:import"),
                                                         reverse("theses:create")],
            "usto_jasur": common + housing + [reverse("core:bmi"), reverse("theses:list"),
                                              reverse("accounts:teacher_detail", args=[teacher.pk])],
            student.username: common + [reverse("core:bmi"), reverse("housing:my"), reverse("research:create"),
                                        reverse("accounts:student_detail", args=[student.pk]),
                                        reverse("theses:document", args=[thesis.pk]), reverse("housing:acts")],
        }
        for username, urls in pages.items():
            self.login(username)
            for url in urls:
                resp = self.client.get(url, follow=True)
                self.assertEqual(resp.status_code, 200, f"{username} -> {url}")
                if resp.get("Content-Type", "").startswith("text/html"):
                    self.assertLess(len(resp.content), 300_000, f"{username} -> {url}: sahifa haddan tashqari katta")
        self.client.logout()
        resp = self.client.get(reverse("core:verify", args=[thesis.verification_code]))
        self.assertContains(resp, "Hujjat haqiqiy")

    def test_scope_isolation(self):
        other = Thesis.objects.exclude(department__faculty__name__startswith="Intellektual").exclude(
            status=Thesis.Status.DRAFT).first()
        self.login("mudir_it")
        self.assertEqual(self.client.get(reverse("theses:detail", args=[other.pk])).status_code, 404)
        self.login("dekan_ibkt")
        self.assertEqual(self.client.get(reverse("theses:detail", args=[other.pk])).status_code, 404)
        self.login("usto_jasur")
        self.assertEqual(self.client.get(reverse("accounts:teacher_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("housing:tutors")).status_code, 403)
        # Ta’lim sifati bo‘limi turar joy moduliga kirmaydi; talaba boshqaruv sahifalariga kirmaydi
        self.login("sifat")
        self.assertEqual(self.client.get(reverse("housing:monitoring")).status_code, 403)
        student = User.objects.get(username="ADTI-21014")
        self.login(student.username)
        self.assertEqual(self.client.get(reverse("housing:houses")).status_code, 403)
        foreign_act = Inspection.objects.exclude(students=student).first()
        self.assertEqual(self.client.get(reverse("housing:act", args=[foreign_act.pk])).status_code, 404)
        # Rektor BMI bo‘yicha qaror qabul qila olmaydi
        pending = Thesis.objects.filter(status=Thesis.Status.PENDING).first()
        self.login("rektor")
        self.assertEqual(self.client.post(reverse("theses:decide", args=[pending.pk]),
                                          {"decision": "approved"}).status_code, 403)

    def test_word_imports_and_full_thesis_workflow(self):
        self.login("mudir_it")
        f = make_docx(["№", "F.I.Sh.", "Lavozimi", "Ilmiy darajasi"], [["1", "Qosimov Anvar Ilhomovich", "Dotsent", "PhD"]])
        resp = self.client.post(reverse("accounts:teacher_import"), {"file": f})
        self.assertContains(resp, "Qosimov Anvar Ilhomovich")
        teacher = User.objects.get(last_name="Qosimov", first_name="Anvar", role=User.Role.TEACHER)
        self.assertEqual(teacher.department.name, IT_DEPT)

        self.login("dekan_ibkt")
        f = make_docx(["Guruh", "Talaba ID (HEMIS)", "F.I.Sh.", "Kurs", "Kafedra"],
                      [["611-22 DI", "999000111", "Valiyev Sanjar Komilovich", "4", "Axborot texnologiyalari"]])
        self.client.post(reverse("accounts:student_import"), {"file": f})
        student = User.objects.get(username="999000111")
        self.assertEqual(student.department.name, IT_DEPT)
        self.assertTrue(Residence.objects.filter(student=student).exists())  # turar joy kartasi avtomatik

        self.login("mudir_it")
        f = make_docx(["№", "Talaba F.I.Sh.", "Talaba ID", "BMI mavzusi", "Ilmiy rahbar F.I.Sh."],
                      [["1", "Valiyev Sanjar", "999000111", "Yangi test mavzusi", "Qosimov Anvar"]])
        self.client.post(reverse("theses:import"), {"file": f})
        thesis = Thesis.objects.get(student=student)
        self.assertEqual(thesis.supervisor, teacher)
        self.client.post(reverse("theses:bulk"), {"action": "send", "ids": [thesis.pk]})
        self.login("dekan_ibkt")
        self.client.post(reverse("theses:decide", args=[thesis.pk]), {"decision": "returned", "comment": "Tuzating"})
        thesis.refresh_from_db()
        self.assertEqual(thesis.status, Thesis.Status.RETURNED)
        self.login("mudir_it")
        self.client.post(reverse("theses:send", args=[thesis.pk]))
        for username in ("dekan_ibkt", "sifat"):
            self.login(username)
            self.client.post(reverse("theses:decide", args=[thesis.pk]), {"decision": "approved", "comment": ""})
        thesis.refresh_from_db()
        self.assertEqual(thesis.status, Thesis.Status.APPROVED)

    def test_student_submits_work_teacher_confirms_scores_credited(self):
        from decimal import Decimal

        teacher = User.objects.get(username="usto_jasur")
        student = User.objects.filter(thesis__supervisor=teacher).first()
        url_create = reverse("research:create")
        # Domla endi ilmiy ish yuklamaydi
        self.login("usto_jasur")
        self.assertEqual(self.client.get(url_create).status_code, 403)

        # 1) Talaba yuklaydi — domla (ilmiy rahbari) avtomatik tanlangan
        self.login(student.username)
        form = self.client.get(url_create).context["form"]
        self.assertEqual(form.fields["teacher"].initial, teacher.pk)
        self.client.post(url_create, {
            "title": "Test maqola", "work_type": "article", "level": "oak", "teacher": teacher.pk,
            "file": SimpleUploadedFile("a.pdf", b"%PDF-1.4"),
        })
        work = ScientificWork.objects.get(title="Test maqola")
        self.assertEqual((work.status, work.submitted_by, work.teacher), ("teacher_review", student, teacher))
        self.assertIn(student, work.students.all())
        self.assertTrue(teacher.notifications.filter(title__startswith="Ilmiy ishni tasdiqlang").exists())

        # Domla tasdiqlamaguncha baholovchilar baholay olmaydi
        criteria = Criterion.objects.filter(is_active=True)
        self.login("mudir_it")
        data = {"decision": "approved", "comment": "", **{f"c_{c.pk}": str(c.max_score) for c in criteria}}
        self.client.post(reverse("research:evaluate", args=[work.pk]), data)
        self.assertFalse(work.evaluations.exists())

        # 2) Domla qaytaradi → talaba tuzatib qayta yuboradi
        self.login("usto_jasur")
        self.client.post(reverse("research:teacher_decide", args=[work.pk]), {"decision": "return", "comment": "DOI qo‘shing"})
        work.refresh_from_db()
        self.assertEqual(work.status, "returned")
        self.login(student.username)
        self.client.post(reverse("research:edit", args=[work.pk]), {
            "title": "Test maqola", "work_type": "article", "level": "oak", "teacher": teacher.pk,
            "link": "https://doi.org/10.1/test"})
        work.refresh_from_db()
        self.assertEqual(work.status, "teacher_review")

        # 3) Domla tasdiqlaydi → baholashga o‘tadi
        self.login("usto_jasur")
        self.client.post(reverse("research:teacher_decide", args=[work.pk]), {"decision": "confirm", "comment": ""})
        work.refresh_from_db()
        self.assertEqual(work.status, "pending")

        # 4) Uch tomon baholaydi → yakuniy ball talaba va domla hisobiga
        before_teacher = sum(w.final_score or 0 for w in ScientificWork.objects.filter(teacher=teacher, status="approved"))
        totals = []
        for username, factor in (("mudir_it", 1.0), ("dekan_ibkt", 0.8), ("sifat", 0.6)):
            self.login(username)
            data = {"decision": "approved", "comment": ""}
            for c in criteria:
                data[f"c_{c.pk}"] = str(c.max_score * factor)
            totals.append(sum(c.max_score * factor for c in criteria))
            self.client.post(reverse("research:evaluate", args=[work.pk]), data)
        work.refresh_from_db()
        self.assertEqual(work.status, ScientificWork.Status.APPROVED)
        self.assertAlmostEqual(float(work.final_score), sum(totals) / 3, places=2)
        after_teacher = sum(w.final_score or 0 for w in ScientificWork.objects.filter(teacher=teacher, status="approved"))
        self.assertEqual(after_teacher - before_teacher, work.final_score)
        self.login(student.username)
        resp = self.client.get(reverse("core:bmi"))
        self.assertContains(resp, "Test maqola")
        self.assertGreaterEqual(resp.context["works_score"], Decimal(work.final_score))
        self.assertTrue(student.notifications.filter(title__contains="hisobingizga yozildi").exists())
        self.assertTrue(teacher.notifications.filter(title__contains="hisobingizga yozildi").exists())

    # --- Turar joy moduli ------------------------------------------------
    def test_scoring_matches_andti_formula(self):
        base = {k: v for k, v in INSPECTION_POST.items() if not k.startswith("app_")}
        base.update({k: True for k, v in base.items() if v == "on"}, students_count=2, living_area=48,
                    rooms_count=3, bedrooms_count=2, appliances={})
        self.assertEqual(scoring.compute(base)["total_score"], 100)
        self.assertEqual(scoring.compute(base)["rating"], "yaxshi")
        r = scoring.compute({**base, "heating_system": "qolbola"})
        self.assertTrue(r["has_critical_hazard"])
        self.assertEqual(r["rating"], "xavfli")
        # 3 ta soz jihoz: Math.round(4.5) = 5 (JavaScript bilan bir xil)
        apps = {k: "yoq" for k, _ in scoring.APPLIANCES}
        apps.update(fridge="soz", tv="soz", ac="soz")
        self.assertEqual(scoring.compute({**base, "appliances": apps})["score_appliances"], 5)
        self.assertEqual(scoring.compute({**base, "living_area": 30})["score_living"], 16)  # 15 kv.m/talaba

    def test_inspection_updates_house_students_and_creates_task(self):
        house = RentalHouse.objects.get(code="XON-01")
        residents = list(User.objects.filter(residence__house=house))
        self.login("usto_jasur")
        data = {**INSPECTION_POST, "heating_system": "qolbola", "notes": "Qo‘lbola pech",
                "photos": [SimpleUploadedFile("a.png", png_bytes(), content_type="image/png")]}
        data.pop("heating_safety")
        resp = self.client.post(reverse("housing:inspect", args=[house.pk]), data)
        act = Inspection.objects.filter(house=house).order_by("-id").first()
        self.assertRedirects(resp, reverse("housing:act", args=[act.pk]))
        self.assertEqual(act.rating, "xavfli")
        self.assertEqual(act.photos.count(), 1)
        self.assertLessEqual(max(act.photos.first().image.width, act.photos.first().image.height), 1200)
        house.refresh_from_db()
        self.assertEqual(house.rating, "xavfli")
        for s in residents:
            self.assertEqual(Residence.objects.get(student=s).status, "xavfli")
        self.assertTrue(ProblemTask.objects.filter(inspection=act, priority="yuqori").exists())
        # Talaba o‘z kabinetida aktni ko‘radi
        self.login(residents[0].username)
        self.assertEqual(self.client.get(reverse("housing:act", args=[act.pk])).status_code, 200)

    def test_portal_and_module_separation(self):
        # Portal: rolga ochiq platformalar tugma sifatida
        expected = {"usto_jasur": ["BMI bo‘limi", "Ijara bo‘limi"], "rektor": ["BMI bo‘limi", "Ijara bo‘limi"],
                    "moderator": ["Ijara bo‘limi"], "sifat": ["BMI bo‘limi"]}
        for username, tiles in expected.items():
            self.login(username)
            resp = self.client.get(reverse("core:dashboard"))
            self.assertContains(resp, "portal-tile")
            for title in ("BMI bo‘limi", "Ijara bo‘limi"):
                tile = f'<span class="name">{title}</span>'
                if title in tiles:
                    self.assertContains(resp, tile, html=False)
                else:
                    self.assertNotContains(resp, tile, html=False)
        # Login’dan keyin portalga yo‘naltiriladi
        self.client.logout()
        resp = self.client.post(reverse("accounts:login"), {"username": "usto_jasur", "password": "demo12345"})
        self.assertRedirects(resp, reverse("core:dashboard"))

        # Talaba: BMI bo‘limida faqat BMI, Ijara bo‘limida faqat turar joy
        student = User.objects.filter(thesis__status=Thesis.Status.APPROVED, residence__house__isnull=False).first()
        self.login(student.username)
        bmi = self.client.get(reverse("core:bmi"))
        self.assertContains(bmi, student.thesis.topic[:30])
        self.assertNotContains(bmi, 'id="turar-joy"')
        self.assertNotContains(bmi, "Mening turar joyim")  # yon menyuda Ijara bandlari yo‘q
        home = self.client.get(reverse("housing:my"))
        self.assertContains(home, 'id="turar-joy"')
        self.assertNotContains(home, student.thesis.topic[:30])

        # O‘qituvchi: BMI bosh sahifasida turar joy bandlari, Ijara bosh sahifasida BMI bandlari yo‘q
        self.login("usto_jasur")
        bmi = self.client.get(reverse("core:bmi"))
        self.assertContains(bmi, "Ilmiy rahbarligimdagi talabalar")
        self.assertNotContains(bmi, "Tyutorlikdagi talabalar")
        housing = self.client.get(reverse("housing:monitoring"))
        self.assertContains(housing, "Tyutorlikdagi talabalar")
        self.assertNotContains(housing, "BMI talabalarim")
        # Moderatorga BMI bo‘limi yopiq
        self.login("moderator")
        self.assertRedirects(self.client.get(reverse("core:bmi")), reverse("core:dashboard"))

    def test_tutor_assignment_by_kafedra(self):
        house = RentalHouse.objects.get(code="XON-03")
        student = User.objects.filter(department__name=IT_DEPT, role=User.Role.STUDENT).exclude(
            residence__house=house).first()
        teacher = User.objects.get(username="usto_jasur")
        self.login("mudir_it")
        resp = self.client.post(reverse("housing:residence_edit", args=[student.pk]), {
            "housing_type": "ijara", "house": house.pk, "address": "", "district": "Andijon shahar",
            "permanent_address": "", "gender": "erkak", "tutor": teacher.pk, "move_in_date": "2026-09-01",
            "landlord_name": "", "landlord_phone": "", "monthly_rent": ""})
        self.assertRedirects(resp, reverse("accounts:student_detail", args=[student.pk]))
        r = Residence.objects.get(student=student)
        self.assertEqual((r.tutor, r.house, r.address), (teacher, house, house.address))
        self.assertEqual(r.history.count(), 1)
        self.login("usto_jasur")
        self.assertEqual(self.client.get(reverse("accounts:student_detail", args=[student.pk])).status_code, 200)

    def test_phone_login_and_rate_limit(self):
        user = User.objects.get(username="usto_jasur")
        resp = self.client.post(reverse("accounts:login"), {"username": user.phone, "password": "demo12345"})
        self.assertRedirects(resp, reverse("core:dashboard"), fetch_redirect_response=False)
        self.client.logout()
        for _ in range(5):
            self.client.post(reverse("accounts:login"), {"username": "rektor", "password": "xato"})
        resp = self.client.post(reverse("accounts:login"), {"username": "rektor", "password": "demo12345"})
        self.assertEqual(resp.status_code, 200)  # bloklangan — kirish yo‘q
        self.assertContains(resp, "10 daqiqadan")

    def test_excel_import_by_dean(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["F.I.Sh (Talaba)", "Guruh", "Telefon", "Kafedra", "Yo‘nalish", "Kurs", "Andijondagi manzili",
                   "Tuman", "Turar joy toifasi"])
        ws.append(["Sobirov Jamshid Rustam o‘g‘li", "210-21 AT", "+998 90 111 22 33", IT_DEPT,
                   "Axborot tizimlari va texnologiyalari", 3, "Boburshoh ko‘chasi 14-uy", "Andijon shahar", "ttj"])
        buf = io.BytesIO()
        wb.save(buf)
        self.login("dekan_ibkt")
        resp = self.client.post(reverse("housing:students_import"),
                                {"file": SimpleUploadedFile("t.xlsx", buf.getvalue())})
        self.assertContains(resp, "Sobirov Jamshid")
        user = User.objects.get(last_name="Sobirov", first_name="Jamshid")
        self.assertTrue(user.username.startswith("ADTI-"))
        self.assertEqual(user.residence.housing_type, "ttj")
        self.assertEqual(user.student_profile.course, 3)

    def test_dean_creates_student_with_housing(self):
        house = RentalHouse.objects.get(code="XON-01")  # IBKT talabalari yashaydigan xonadon (dekan doirasida)
        teacher = User.objects.get(username="usto_jasur")
        dept = User.objects.get(username="mudir_it").department
        self.login("dekan_ibkt")
        resp = self.client.post(reverse("housing:student_create"), {
            "s-last_name": "Olimov", "s-first_name": "Botir", "s-middle_name": "", "s-phone": "+998 90 000 11 22",
            "s-email": "", "s-student_id": "ADTI-77777", "s-direction": "", "s-department": dept.pk,
            "s-course": "2", "s-group_name": "211-24", "s-education_form": "kunduzgi",
            "r-housing_type": "ijara", "r-house": house.pk, "r-address": "", "r-district": "Andijon shahar",
            "r-permanent_address": "Namangan", "r-gender": "erkak", "r-tutor": teacher.pk, "r-move_in_date": "",
            "r-landlord_name": "", "r-landlord_phone": "", "r-monthly_rent": "",
        })
        self.assertEqual(resp.status_code, 302, getattr(resp, "context", None) and [
            resp.context["sform"].errors, resp.context["rform"].errors])
        student = User.objects.get(username="ADTI-77777")
        self.assertRedirects(resp, reverse("accounts:student_detail", args=[student.pk]))
        r = student.residence
        self.assertEqual((r.house, r.tutor, r.permanent_address, r.address), (house, teacher, "Namangan", house.address))


class ProfileAvatarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0, stdout=io.StringIO())

    def setUp(self):
        import tempfile

        from django.test import override_settings

        self._media = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._media.name)
        self._override.enable()

    def tearDown(self):
        self._override.disable()
        self._media.cleanup()

    def _post(self, user, **extra):
        data = {"last_name": user.last_name, "first_name": user.first_name, "middle_name": user.middle_name,
                "phone": "+998 90 777 66 55", "email": "", **extra}
        return self.client.post(reverse("accounts:edit_profile"), data)

    def test_every_role_can_upload_avatar(self):
        for username in ("admin", "rektor", "moderator", "sifat", "dekan_ibkt", "mudir_it", "usto_jasur",
                         "ADTI-25001"):
            user = User.objects.get(username=username)
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("accounts:edit_profile")).status_code, 200, username)
            resp = self._post(user, avatar_file=SimpleUploadedFile("me.png", png_bytes(), content_type="image/png"))
            self.assertRedirects(resp, reverse("accounts:my_profile"), fetch_redirect_response=False)
            user.refresh_from_db()
            self.assertTrue(user.avatar, username)
            self.assertEqual((user.avatar.width, user.avatar.height), (400, 400))
            self.assertEqual(user.phone, "+998 90 777 66 55")
            # Rasm yuqori panelda (va profilda) ko‘rinadi
            self.assertContains(self.client.get(reverse("accounts:my_profile"), follow=True), user.avatar.url)

    def test_remove_and_reject_non_image(self):
        user = User.objects.get(username="usto_jasur")
        self.client.force_login(user)
        self._post(user, avatar_file=SimpleUploadedFile("me.png", png_bytes(), content_type="image/png"))
        user.refresh_from_db()
        old = user.avatar.name
        resp = self._post(user, avatar_file=SimpleUploadedFile("x.png", b"not an image", content_type="image/png"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "rasm emas")
        user.refresh_from_db()
        self.assertEqual(user.avatar.name, old)
        self._post(user, remove_avatar="on")
        user.refresh_from_db()
        self.assertFalse(user.avatar)

    def test_official_name_locked_for_student_but_editable_for_staff(self):
        student = User.objects.get(username="ADTI-25001")
        self.client.force_login(student)
        self._post(student, last_name="Boshqa")
        student.refresh_from_db()
        self.assertNotEqual(student.last_name, "Boshqa")
        dean = User.objects.get(username="dekan_ibkt")
        self.client.force_login(dean)
        self._post(dean, last_name="Yangiyev")
        dean.refresh_from_db()
        self.assertEqual(dean.last_name, "Yangiyev")
