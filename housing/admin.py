from django.contrib import admin

from .models import Inspection, InspectionPhoto, ProblemTask, RentalHouse, Residence


@admin.register(RentalHouse)
class RentalHouseAdmin(admin.ModelAdmin):
    list_display = ("code", "address", "district", "landlord_name", "rating", "condition_score", "last_visited_at")
    list_filter = ("district", "rating", "house_type", "rent_contract")
    search_fields = ("code", "address", "landlord_name", "neighborhood")


@admin.register(Residence)
class ResidenceAdmin(admin.ModelAdmin):
    list_display = ("student", "housing_type", "house", "tutor", "status", "last_visited_at")
    list_filter = ("housing_type", "status")
    search_fields = ("student__last_name", "student__first_name", "address")
    raw_id_fields = ("student", "tutor", "house")


class PhotoInline(admin.TabularInline):
    model = InspectionPhoto
    extra = 0


@admin.register(Inspection)
class InspectionAdmin(admin.ModelAdmin):
    list_display = ("act_number", "house", "teacher_name", "visit_date", "total_score", "rating")
    list_filter = ("rating", "has_critical_hazard", "faculty")
    inlines = [PhotoInline]


@admin.register(ProblemTask)
class ProblemTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "house", "priority", "status", "deadline")
    list_filter = ("status", "priority")
