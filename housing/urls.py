from django.urls import path

from . import views

app_name = "housing"

urlpatterns = [
    path("", views.monitoring, name="monitoring"),
    path("xonadonlar/", views.houses, name="houses"),
    path("talabalar/", views.students, name="students"),
    path("talabalar/yangi/", views.student_create, name="student_create"),
    path("talabalar/import/", views.students_import, name="students_import"),
    path("talabalar/import/shablon/", views.import_template, name="import_template"),
    path("talabalar/<int:pk>/turar-joy/", views.residence_edit, name="residence_edit"),
    path("xarita/", views.map_view, name="map"),
    path("aktlar/", views.acts, name="acts"),
    path("aktlar/<int:pk>/", views.act_detail, name="act"),
    path("anketa/", views.inspect, name="inspect_start"),
    path("anketa/<int:house_pk>/", views.inspect, name="inspect"),
    path("muammolar/", views.problems, name="problems"),
    path("muammolar/<int:pk>/holat/", views.problem_status, name="problem_status"),
    path("xodimlar/", views.tutors, name="tutors"),
    path("tahlil/", views.analytics, name="analytics"),
    path("mening/", views.my_housing, name="my"),
]
