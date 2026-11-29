"""Talabalar turar joyi monitoringi (ANDTI RENT moduli).

Talaba, o‘qituvchi (tyutor), fakultet va kafedra — platformaning umumiy hisoblari va
tuzilmasi (accounts / core). Bu yerda faqat turar joyga oid ma’lumotlar saqlanadi.
"""
from django.conf import settings
from django.db import models
from django.urls import reverse

ANDIJON_LAT = 40.7821
ANDIJON_LNG = 72.3442


class Rating(models.TextChoices):
    YAXSHI = "yaxshi", "Yaxshi"
    QONIQARLI = "qoniqarli", "Qoniqarli"
    OGOHLANTIRISH = "ogohlantirish", "Ogohlantirish"
    QONIQARSIZ = "qoniqarsiz", "Qoniqarsiz"
    XAVFLI = "xavfli", "Xavfli"
    KUZATILMAGAN = "kuzatilmagan", "Kuzatilmagan"


RATING_COLORS = {
    "yaxshi": "success", "qoniqarli": "warning", "ogohlantirish": "warning",
    "qoniqarsiz": "danger", "xavfli": "danger", "kuzatilmagan": "secondary",
}


class RentalHouse(models.Model):
    class HouseType(models.TextChoices):
        KVARTIRA = "kvartira", "Kvartira"
        HOVLI = "hovli", "Hovli uy"

    code = models.CharField("Xonadon kodi", max_length=20, blank=True)
    district = models.CharField("Tuman / shahar", max_length=120, default="Andijon shahar")
    neighborhood = models.CharField("MFY", max_length=150, blank=True)
    address = models.CharField("Manzil (ko‘cha, uy)", max_length=255)
    landlord_name = models.CharField("Uy egasi F.I.Sh.", max_length=150)
    landlord_phone = models.CharField("Uy egasi telefoni", max_length=30, blank=True)
    house_type = models.CharField("Uy turi", max_length=20, choices=HouseType.choices, default=HouseType.KVARTIRA)
    total_area = models.PositiveIntegerField("Umumiy maydon (kv.m)", default=65)
    living_area = models.PositiveIntegerField("Yashash maydoni (kv.m)", default=42)
    rooms_count = models.PositiveSmallIntegerField("Xonalar soni", default=3)
    bedrooms_count = models.PositiveSmallIntegerField("Yotoqxonalar soni", default=2)
    monthly_rent = models.PositiveIntegerField("Oylik ijara (so‘m)", default=0)
    rent_contract = models.BooleanField("Ijara shartnomasi (soliqdan o‘tgan)", default=False)
    latitude = models.FloatField(default=ANDIJON_LAT)
    longitude = models.FloatField(default=ANDIJON_LNG)
    condition_score = models.PositiveSmallIntegerField("Holat bali", null=True, blank=True)
    rating = models.CharField("Baho", max_length=20, choices=Rating.choices, default=Rating.KUZATILMAGAN)
    responsible = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="responsible_houses", verbose_name="Mas’ul xodim",
    )
    responsible_name = models.CharField(max_length=200, blank=True)
    last_visited_at = models.DateField("Oxirgi tashrif", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ijara xonadoni"
        verbose_name_plural = "Ijara xonadonlari"
        ordering = ["address"]

    def __str__(self):
        return f"{self.code} — {self.address}" if self.code else self.address

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.code:
            self.code = f"XON-{self.pk:02d}"
            RentalHouse.objects.filter(pk=self.pk).update(code=self.code)

    @property
    def rating_color(self):
        return RATING_COLORS.get(self.rating, "secondary")

    @property
    def residents_list(self):
        return [r.student for r in self.residents.select_related("student").all()]


class Residence(models.Model):
    """Talabaning turar joyi to‘g‘risidagi ma’lumotlar (har bir talabaga bittadan)."""

    class HousingType(models.TextChoices):
        IJARA = "ijara", "Ijara xonadoni"
        TTJ = "ttj", "Talabalar turar joyi (TTJ)"
        QARINDOSH = "qarindosh", "Yaqin qarindoshinikida"
        UY = "uy", "Doimiy o‘z uyi"

    class Gender(models.TextChoices):
        ERKAK = "erkak", "O‘g‘il bola"
        AYOL = "ayol", "Qiz bola"

    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="residence")
    gender = models.CharField("Jinsi", max_length=10, choices=Gender.choices, blank=True)
    permanent_address = models.CharField("Doimiy yashash manzili", max_length=255, blank=True)
    address = models.CharField("Andijondagi yashash manzili", max_length=255, blank=True)
    district = models.CharField("Tuman", max_length=120, blank=True, default="Andijon shahar")
    housing_type = models.CharField("Turar joy toifasi", max_length=20, choices=HousingType.choices,
                                    default=HousingType.IJARA)
    house = models.ForeignKey(RentalHouse, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="residents", verbose_name="Ijara xonadoni")
    tutor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="tutees", verbose_name="Tyutor (mas’ul ustoz)", limit_choices_to={"role": "teacher"},
    )
    move_in_date = models.DateField("Ko‘chib kelgan sana", null=True, blank=True)
    status = models.CharField("Holati", max_length=20, choices=Rating.choices, default=Rating.KUZATILMAGAN)
    last_visited_at = models.DateField("Oxirgi o‘rganilgan sana", null=True, blank=True)
    rent_contract = models.BooleanField("Ijara shartnomasi", default=False)
    landlord_name = models.CharField("Uy egasi F.I.Sh.", max_length=150, blank=True)
    landlord_phone = models.CharField("Uy egasi telefoni", max_length=30, blank=True)
    monthly_rent = models.PositiveIntegerField("Oylik ijara (so‘m)", null=True, blank=True)
    latitude = models.FloatField(default=ANDIJON_LAT)
    longitude = models.FloatField(default=ANDIJON_LNG)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Talaba turar joyi"
        verbose_name_plural = "Talabalar turar joylari"

    def __str__(self):
        return f"{self.student.full_name}: {self.get_housing_type_display()}"

    @property
    def status_color(self):
        return RATING_COLORS.get(self.status, "secondary")

    @property
    def gender_value(self):
        if self.gender:
            return self.gender
        name = (self.student.full_name or "").lower()
        return "ayol" if any(w in name for w in ("qizi", "bonu", "begim")) else "erkak"


class ResidenceHistory(models.Model):
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="history")
    house = models.ForeignKey(RentalHouse, on_delete=models.SET_NULL, null=True, blank=True)
    address = models.CharField(max_length=255)
    move_in_date = models.DateField(null=True, blank=True)
    move_out_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-move_in_date"]


class Inspection(models.Model):
    """Xonadonni o‘rganish anketasi va rasmiy dalolatnoma (akt)."""

    class Heating(models.TextChoices):
        MARKAZIY = "markaziy", "Markaziy isitish"
        TABIIY_GAZ = "tabiiy_gaz", "Tabiiy gaz (pech)"
        ELEKTR = "elektr", "Elektr isitkich"
        KOMIR = "komir", "Ko‘mir"
        OTIN = "otin", "O‘tin"
        QOLBOLA = "qolbola", "Qo‘lbola pech (XAVFLI!)"

    class Gas(models.TextChoices):
        TABIIY = "tabiiy_gaz", "Tabiiy gaz"
        SUYULTIRILGAN = "suyultirilgan_gaz", "Suyultirilgan gaz (ballon)"
        YOQ = "mavjud_emas", "Mavjud emas"

    class Water(models.TextChoices):
        MARKAZIY = "markaziy", "Markaziy vodoprovod"
        QUDUQ = "quduq", "Hovli qudug‘i (nasos)"
        BOSHQA = "boshqa", "Boshqa"

    class Sewerage(models.TextChoices):
        MARKAZIY = "markaziy", "Markaziy kanalizatsiya"
        MAHALLIY = "mahalliy", "Mahalliy (septik)"
        YOQ = "mavjud_emas", "Mavjud emas"

    class Internet(models.TextChoices):
        WIFI = "wifi", "Wi-Fi (optika)"
        MOBIL = "mobil", "Mobil internet"
        YOQ = "mavjud_emas", "Mavjud emas"

    class Toilet(models.TextChoices):
        ICHKI = "ichki", "Ichki"
        TASHQI = "tashqi", "Tashqi (hovlida)"

    class Clean(models.TextChoices):
        ALO = "alo", "A’lo darajada"
        YAXSHI = "yaxshi", "Yaxshi (qoniqarli)"
        QONIQARSIZ = "qoniqarsiz", "Qoniqarsiz"

    act_number = models.CharField("Akt raqami", max_length=40, blank=True)
    house = models.ForeignKey(RentalHouse, on_delete=models.CASCADE, related_name="inspections")
    house_address = models.CharField(max_length=255)
    neighborhood = models.CharField(max_length=150, blank=True)
    students = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="housing_inspections", blank=True)
    student_names = models.TextField(blank=True)
    group = models.CharField(max_length=50, blank=True)
    faculty = models.ForeignKey("core.Faculty", on_delete=models.SET_NULL, null=True, blank=True)
    department = models.ForeignKey("core.Department", on_delete=models.SET_NULL, null=True, blank=True)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                related_name="conducted_inspections", verbose_name="Mas’ul ustoz / tyutor")
    teacher_name = models.CharField(max_length=200)
    inspector_name = models.CharField("Profilaktika inspektori", max_length=200, blank=True)
    visit_date = models.DateField("Tashrif sanasi")
    latitude = models.FloatField(default=ANDIJON_LAT)
    longitude = models.FloatField(default=ANDIJON_LNG)
    gps_verified = models.BooleanField(default=False)

    # A. Isitish va kommunal sharoitlar
    heating_system = models.CharField("Isitish tizimi", max_length=20, choices=Heating.choices,
                                      default=Heating.TABIIY_GAZ)
    gas_type = models.CharField("Gaz ta’minoti", max_length=20, choices=Gas.choices, default=Gas.TABIIY)
    electricity = models.BooleanField("Elektr ta’minoti", default=True)
    drinking_water = models.CharField("Ichimlik suvi", max_length=20, choices=Water.choices, default=Water.MARKAZIY)
    hot_water = models.BooleanField("Issiq suv", default=True)
    sewerage = models.CharField("Kanalizatsiya", max_length=20, choices=Sewerage.choices, default=Sewerage.MARKAZIY)
    internet = models.CharField("Internet", max_length=20, choices=Internet.choices, default=Internet.WIFI)
    bathroom = models.BooleanField("Hammom / dush", default=True)
    toilet = models.CharField("Hojatxona", max_length=10, choices=Toilet.choices, default=Toilet.ICHKI)

    # B. Maishiy texnika va jihozlar (soz / nosoz / yoq)
    appliances = models.JSONField(default=dict, blank=True)

    # C. Sig‘im va maydon
    total_area = models.PositiveIntegerField("Umumiy maydon (kv.m)", default=70)
    living_area = models.PositiveIntegerField("Yashash maydoni (kv.m)", default=45)
    rooms_count = models.PositiveSmallIntegerField("Xonalar soni", default=3)
    bedrooms_count = models.PositiveSmallIntegerField("Yotoqxonalar soni", default=2)
    total_residents = models.PositiveSmallIntegerField("Jami yashovchilar", default=1)
    students_count = models.PositiveSmallIntegerField(default=1)
    area_per_student = models.PositiveIntegerField(default=0)

    # D. Sanitariya va gigiyena
    cleanliness = models.CharField("Xonadon tozaligi", max_length=20, choices=Clean.choices, default=Clean.ALO)
    kitchen_cleanliness = models.CharField("Oshxona holati", max_length=20, choices=Clean.choices, default=Clean.ALO)
    bathroom_condition = models.CharField("Hojatxona holati", max_length=20, choices=Clean.choices,
                                          default=Clean.ALO)
    waste_management = models.BooleanField("Chiqindilar tartibli", default=True)
    ventilation = models.BooleanField("Shamollatish", default=True)
    natural_light = models.BooleanField("Tabiiy yorug‘lik", default=True)
    mold_or_humidity = models.BooleanField("Zax / mog‘or bor", default=False)

    # E. Xavfsizlik holati
    gas_appliance_safety = models.BooleanField("Gaz jihozlari soz", default=True)
    electrical_wiring_safety = models.BooleanField("Elektr simlari xavfsiz", default=True)
    heating_safety = models.BooleanField("Isitish uskunasi xavfsiz", default=True)
    fire_safety = models.BooleanField("Yong‘in xavfsizligi", default=True)
    door_window_condition = models.BooleanField("Eshik-derazalar soz", default=True)
    emergency_exit = models.BooleanField("Favqulodda chiqish yo‘lagi", default=True)
    gas_detector = models.BooleanField("Is gazi detektori", default=True)

    # 100 ballik baholash natijalari
    score_living = models.PositiveSmallIntegerField(default=0)
    score_heating = models.PositiveSmallIntegerField(default=0)
    score_sanitation = models.PositiveSmallIntegerField(default=0)
    score_appliances = models.PositiveSmallIntegerField(default=0)
    score_study = models.PositiveSmallIntegerField(default=0)
    score_safety = models.PositiveSmallIntegerField(default=0)
    total_score = models.PositiveSmallIntegerField("Jami ball", default=0)
    rating = models.CharField("Baho", max_length=20, choices=Rating.choices, default=Rating.YAXSHI)
    has_critical_hazard = models.BooleanField("Xavfli holat", default=False)

    notes = models.TextField("Ustoz / tyutor xulosasi", blank=True)
    assigned_measures = models.TextField("Belgilangan chora-tadbirlar", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "O‘rganish akti"
        verbose_name_plural = "O‘rganish aktlari"
        ordering = ["-visit_date", "-id"]

    def __str__(self):
        return self.act_number or f"Akt #{self.pk}"

    def get_absolute_url(self):
        return reverse("housing:act", args=[self.pk])

    @property
    def rating_color(self):
        return RATING_COLORS.get(self.rating, "secondary")


class InspectionPhoto(models.Model):
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="inspections/%Y/%m/")
    created_at = models.DateTimeField(auto_now_add=True)


class ProblemTask(models.Model):
    """Aniqlangan muammolar va topshiriqlar."""

    class Status(models.TextChoices):
        YANGI = "yangi", "Yangi"
        KORIB = "korib_chiqilmoqda", "Ko‘rib chiqilmoqda"
        BARTARAF = "bartaraf_etilmoqda", "Bartaraf etilmoqda"
        HAL = "hal_etilgan", "Hal etilgan"

    class Priority(models.TextChoices):
        YUQORI = "yuqori", "Yuqori xavf"
        ORTA = "orta", "O‘rta"
        PAST = "past", "Past"

    house = models.ForeignKey(RentalHouse, on_delete=models.CASCADE, related_name="problems",
                              verbose_name="Xonadon")
    house_address = models.CharField(max_length=255, blank=True)
    student_name = models.CharField(max_length=255, blank=True)
    inspection = models.ForeignKey(Inspection, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="tasks")
    title = models.CharField("Muammo nomi", max_length=255)
    description = models.TextField("Batafsil tavsif", blank=True)
    photo_proof = models.ImageField("Foto dalil", upload_to="problems/%Y/%m/", null=True, blank=True)
    responsible_person = models.CharField("Mas’ul shaxs", max_length=255)
    deadline = models.DateField("Bartaraf etish muddati")
    priority = models.CharField("Ustuvorlik", max_length=10, choices=Priority.choices, default=Priority.YUQORI)
    status = models.CharField("Holati", max_length=30, choices=Status.choices, default=Status.YANGI)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+")
    created_at = models.DateField(auto_now_add=True)
    resolved_at = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "Muammo / topshiriq"
        verbose_name_plural = "Muammolar va topshiriqlar"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title

    @property
    def status_color(self):
        return {"yangi": "primary", "korib_chiqilmoqda": "info", "bartaraf_etilmoqda": "warning",
                "hal_etilgan": "success"}.get(self.status, "secondary")

    @property
    def priority_color(self):
        return {"yuqori": "danger", "orta": "warning", "past": "success"}.get(self.priority, "secondary")
