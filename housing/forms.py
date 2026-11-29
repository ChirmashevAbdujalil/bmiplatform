from django import forms

from accounts.forms import StyledFormMixin
from accounts.models import User

from .models import Inspection, ProblemTask, RentalHouse, Residence
from .scoring import APPLIANCE_STATES, APPLIANCES

DISTRICTS = ["Andijon shahar", "Oltinko‘l tumani", "Asaka tumani", "Andijon tumani", "Xo‘jaobod tumani",
             "Baliqchi tumani", "Izboskan tumani", "Jalaquduq tumani", "Marhamat tumani", "Paxtaobod tumani",
             "Qo‘rg‘ontepa tumani", "Shahrixon tumani", "Ulug‘nor tumani", "Xonobod shahar"]


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    """Bir nechta rasmni qabul qiluvchi maydon (Django hujjatidagi tavsiya bo‘yicha)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*", "class": "d-none"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data if d]
        return [single(data, initial)] if data else []


class HouseForm(StyledFormMixin, forms.ModelForm):
    latitude = forms.FloatField(required=False, widget=forms.HiddenInput)
    longitude = forms.FloatField(required=False, widget=forms.HiddenInput)
    gps_verified = forms.BooleanField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = RentalHouse
        fields = ["district", "neighborhood", "address", "landlord_name", "landlord_phone", "house_type",
                  "total_area", "living_area", "rooms_count", "monthly_rent", "rent_contract"]
        widgets = {"district": forms.Select(choices=[(d, d) for d in DISTRICTS])}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["neighborhood"].widget.attrs["placeholder"] = "Masalan: Nayman MFY"
        self.fields["address"].widget.attrs["placeholder"] = "Masalan: Bobur shoh ko‘chasi, 24-uy"
        self.fields["landlord_name"].widget.attrs["placeholder"] = "Uy egasi ismi..."
        self.fields["landlord_phone"].initial = "+998 90 "
        self._style()


class InspectionForm(StyledFormMixin, forms.ModelForm):
    latitude = forms.FloatField(widget=forms.HiddenInput)
    longitude = forms.FloatField(widget=forms.HiddenInput)
    gps_verified = forms.BooleanField(required=False, widget=forms.HiddenInput)
    photos = MultipleImageField(required=False, label="Xonadon fotosuratlari")

    BOOL_FIELDS = [
        "electricity", "hot_water", "bathroom", "waste_management", "ventilation", "natural_light",
        "mold_or_humidity", "gas_appliance_safety", "electrical_wiring_safety", "heating_safety", "fire_safety",
        "door_window_condition", "emergency_exit", "gas_detector",
    ]

    class Meta:
        model = Inspection
        fields = [
            "heating_system", "gas_type", "electricity", "drinking_water", "hot_water", "sewerage", "internet",
            "bathroom", "toilet", "total_area", "living_area", "rooms_count", "bedrooms_count", "total_residents",
            "cleanliness", "kitchen_cleanliness", "bathroom_condition", "waste_management", "ventilation",
            "natural_light", "mold_or_humidity", "gas_appliance_safety", "electrical_wiring_safety",
            "heating_safety", "fire_safety", "door_window_condition", "emergency_exit", "gas_detector",
            "inspector_name", "notes", "assigned_measures",
        ]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 2, "placeholder": "Xonadon sharoiti haqida qisqa izoh yoki tavsiya..."}),
            "assigned_measures": forms.Textarea(attrs={"rows": 2, "placeholder": "Belgilangan chora-tadbirlar va muddatlar"}),
        }

    def __init__(self, *args, house=None, **kwargs):
        super().__init__(*args, **kwargs)
        for key, label in APPLIANCES:
            self.fields[f"app_{key}"] = forms.ChoiceField(label=label, choices=APPLIANCE_STATES, initial="soz")
        if house is not None and not self.is_bound:
            self.initial.update({
                "total_area": house.total_area or 70, "living_area": house.living_area or 45,
                "rooms_count": house.rooms_count or 3, "bedrooms_count": house.bedrooms_count or 2,
                "latitude": house.latitude, "longitude": house.longitude,
                "total_residents": max(1, house.residents.count()),
            })
        self.fields["inspector_name"].widget.attrs["placeholder"] = "Masalan: Katta leytenant M. Ergashev"
        self._style()
        self.fields["photos"].widget.attrs["class"] = "d-none"

    def appliance_fields(self):
        return [self[f"app_{key}"] for key, _ in APPLIANCES]

    def payload(self):
        data = {k: v for k, v in self.cleaned_data.items() if not k.startswith("app_") and k != "photos"}
        data["appliances"] = {key: self.cleaned_data[f"app_{key}"] for key, _ in APPLIANCES}
        return data


class ProblemForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ProblemTask
        fields = ["house", "title", "description", "responsible_person", "deadline", "priority", "photo_proof"]
        widgets = {
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, houses=None, **kwargs):
        super().__init__(*args, **kwargs)
        if houses is not None:
            self.fields["house"].queryset = houses
        self.fields["house"].label = "Qaysi xonadon bo‘yicha"
        self._style()


class ResidenceForm(StyledFormMixin, forms.ModelForm):
    """Talabaning turar joy ma’lumotlari va tyutorini biriktirish."""

    class Meta:
        model = Residence
        fields = ["housing_type", "house", "address", "district", "permanent_address", "gender", "tutor",
                  "move_in_date", "rent_contract", "landlord_name", "landlord_phone", "monthly_rent"]
        widgets = {
            "move_in_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "district": forms.Select(choices=[(d, d) for d in DISTRICTS]),
        }

    def __init__(self, *args, tutors=None, houses=None, **kwargs):
        super().__init__(*args, **kwargs)
        if tutors is not None:
            self.fields["tutor"].queryset = tutors.order_by("last_name")
        self.fields["tutor"].label_from_instance = lambda u: f"{u.full_name} ({u.department or '—'})"
        if houses is not None:
            self.fields["house"].queryset = houses
        self._style()


class ExcelImportForm(StyledFormMixin, forms.Form):
    file = forms.FileField(label="Excel fayl (.xlsx)")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["file"].widget.attrs["accept"] = ".xlsx"
        self._style()

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not f.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Faqat .xlsx formatidagi Excel fayl qabul qilinadi.")
        return f


def tutor_choices_for(user):
    from .permissions import scope_tutors

    if user.is_teacher:
        return User.objects.filter(pk=user.pk)
    return scope_tutors(user)
