"""100 ballik avtomatik baholash — ANDTI RENT (InspectionModal.tsx) formulasining aynan ko‘chirmasi."""

APPLIANCES = [
    ("fridge", "Muzlatkich"),
    ("washingMachine", "Kir yuvish mashinasi"),
    ("gasStove", "Gaz plitasi"),
    ("electricStove", "Elektr plita"),
    ("studyDesk", "Dars stoli"),
    ("beddings", "To‘shak / krovat"),
    ("furniture", "Shkaf / mebel"),
    ("tv", "Televizor"),
    ("ac", "Konditsioner"),
    ("vacuum", "Changyutgich"),
]
APPLIANCE_STATES = [("soz", "Soz"), ("nosoz", "Nosoz"), ("yoq", "Yo‘q")]


def js_round(x):
    """JavaScript Math.round bilan bir xil yaxlitlash (0.5 har doim yuqoriga)."""
    import math

    return math.floor(x + 0.5)


def compute(data):
    """data — anketa maydonlari (dict yoki obyekt atributlari). Natija: ballar, baho va xavf belgisi."""
    get = data.get if isinstance(data, dict) else lambda k, d=None: getattr(data, k, d)

    living_area = int(get("living_area", 0) or 0)
    students_count = int(get("students_count", 0) or 0)
    rooms = int(get("rooms_count", 0) or 0)
    bedrooms = int(get("bedrooms_count", 0) or 0)
    area_per_student = js_round(living_area / students_count) if students_count > 0 else living_area

    living = 0
    if area_per_student >= 16:
        living += 10
    elif area_per_student >= 10:
        living += 6
    else:
        living += 3
    living += 5 if rooms >= 3 else 3
    living += 5 if bedrooms >= 2 else 2

    heating_system = get("heating_system")
    heating = 0
    if heating_system in ("markaziy", "tabiiy_gaz"):
        heating += 8
    elif heating_system == "elektr":
        heating += 5
    else:
        heating += 1
    if get("electricity"):
        heating += 4
    heating += 3 if get("drinking_water") == "markaziy" else 1
    if get("hot_water"):
        heating += 3
    if get("internet") != "mavjud_emas":
        heating += 2

    def grade(value, top, mid):
        return top if value == "alo" else mid if value == "yaxshi" else 1

    sanitation = grade(get("cleanliness"), 6, 4) + grade(get("kitchen_cleanliness"), 5, 3) + \
        grade(get("bathroom_condition"), 5, 3)
    if not get("mold_or_humidity"):
        sanitation += 2
    if get("ventilation") and get("natural_light"):
        sanitation += 2

    appliances = get("appliances") or {}
    values = [appliances.get(key, "soz") for key, _ in APPLIANCES]
    good = sum(1 for v in values if v == "soz")
    score_appliances = min(15, js_round((good / 10) * 15))

    study = 0
    if appliances.get("studyDesk", "soz") == "soz":
        study += 5
    if appliances.get("beddings", "soz") == "soz":
        study += 3
    if get("natural_light"):
        study += 2

    safety = 0
    if get("gas_appliance_safety"):
        safety += 4
    if get("electrical_wiring_safety"):
        safety += 3
    if get("heating_safety"):
        safety += 3
    if get("gas_detector"):
        safety += 3
    if get("fire_safety"):
        safety += 2

    total = min(100, living + heating + sanitation + score_appliances + study + safety)
    critical = (
        heating_system == "qolbola"
        or not get("gas_appliance_safety")
        or not get("electrical_wiring_safety")
        or not get("heating_safety")
        or bool(get("mold_or_humidity"))
    )
    if critical or total < 60:
        rating = "xavfli"
    elif total < 85:
        rating = "qoniqarli"
    else:
        rating = "yaxshi"

    return {
        "area_per_student": area_per_student,
        "score_living": living,
        "score_heating": heating,
        "score_sanitation": sanitation,
        "score_appliances": score_appliances,
        "score_study": study,
        "score_safety": safety,
        "total_score": total,
        "rating": rating,
        "has_critical_hazard": critical,
    }
