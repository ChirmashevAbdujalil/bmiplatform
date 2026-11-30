from decimal import Decimal

from django import forms

from accounts.forms import StyledFormMixin
from accounts.models import User

from .models import Criterion, Evaluation, ScientificWork


class WorkForm(StyledFormMixin, forms.ModelForm):
    """Talaba ilmiy ishni yuklaydi va hammuallif domlasini (ilmiy rahbarini) belgilaydi."""

    class Meta:
        model = ScientificWork
        fields = [
            "title", "work_type", "level", "teacher", "publication", "publication_date", "link",
            "students", "other_authors", "annotation", "file",
        ]
        widgets = {
            "publication_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "annotation": forms.Textarea(attrs={"rows": 3}),
            "students": forms.CheckboxSelectMultiple,
        }
        labels = {"students": "Boshqa hammuallif talabalar"}
        help_texts = {
            "teacher": "Ish shu domla bilan hammualliflikda. Domla tasdiqlagach, ish baholashga o‘tadi; "
                       "tasdiqlangan ball sizning va domlangizning hisobiga yoziladi.",
            "students": "Ixtiyoriy: shu ishda ishtirok etgan kursdoshlaringiz (ballar ularning hisobiga ham yoziladi).",
            "other_authors": "Platformada bo‘lmagan mualliflar. Masalan: Karimov A.B., Toshpulatov D.",
        }

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        teachers = User.objects.filter(role=User.Role.TEACHER, is_active=True)
        classmates = User.objects.filter(role=User.Role.STUDENT, is_active=True).exclude(pk=student.pk)
        if student.department_id:
            teachers = teachers.filter(department=student.department)
            classmates = classmates.filter(department=student.department)
        elif student.faculty_id:
            teachers = teachers.filter(department__faculty=student.faculty)
            classmates = classmates.filter(faculty=student.faculty)
        supervisor = getattr(getattr(student, "thesis", None), "supervisor", None) if hasattr(student, "thesis") \
            else None
        if supervisor is not None:
            teachers = teachers | User.objects.filter(pk=supervisor.pk)
            if not self.instance.pk:
                self.fields["teacher"].initial = supervisor.pk
        self.fields["teacher"].queryset = teachers.distinct().order_by("last_name")
        self.fields["teacher"].label_from_instance = lambda u: (
            f"{u.full_name}{' — ilmiy rahbaringiz' if supervisor and u.pk == supervisor.pk else ''}")
        self.fields["students"].queryset = classmates.order_by("last_name")
        self.fields["students"].required = False
        self.fields["students"].label_from_instance = lambda u: (
            f"{u.full_name} ({getattr(getattr(u, 'student_profile', None), 'group_name', '')})"
        )
        self._style()
        self.fields["students"].widget.attrs["class"] = "form-check-input"


class TeacherDecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=[("confirm", "Tasdiqlayman"), ("return", "Qaytaraman")])
    comment = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}))

    def clean(self):
        data = super().clean()
        if data.get("decision") == "return" and not (data.get("comment") or "").strip():
            self.add_error("comment", "Qaytarish sababini yozing.")
        return data


class CriterionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Criterion
        fields = ["name", "description", "max_score", "order", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class EvaluationForm(forms.Form):
    decision = forms.ChoiceField(label="Qaror", choices=Evaluation.Decision.choices, widget=forms.RadioSelect)
    comment = forms.CharField(label="Izoh / tavsiya", required=False,
                              widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}))

    def __init__(self, *args, criteria=(), instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.criteria = list(criteria)
        existing = {s.criterion_id: s.score for s in instance.scores.all()} if instance else {}
        for c in self.criteria:
            self.fields[f"c_{c.pk}"] = forms.DecimalField(
                label=c.name, min_value=Decimal("0"), max_value=Decimal(c.max_score), decimal_places=2,
                max_digits=5, help_text=c.description, initial=existing.get(c.pk),
                widget=forms.NumberInput(attrs={
                    "class": "form-control score-input", "step": "0.5", "min": 0, "max": c.max_score,
                }),
            )
        if instance:
            self.fields["decision"].initial = instance.decision
            self.fields["comment"].initial = instance.comment
        else:
            self.fields["decision"].initial = Evaluation.Decision.APPROVED

    def score_fields(self):
        return [(c, self[f"c_{c.pk}"]) for c in self.criteria]

    def clean(self):
        data = super().clean()
        if data.get("decision") == Evaluation.Decision.RETURNED and not (data.get("comment") or "").strip():
            self.add_error("comment", "Qaytarish sababini yozing.")
        return data
