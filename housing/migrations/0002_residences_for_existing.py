from django.db import migrations


def create_residences(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Residence = apps.get_model("housing", "Residence")
    for user in User.objects.filter(role="student"):
        Residence.objects.get_or_create(student=user)


class Migration(migrations.Migration):
    dependencies = [("housing", "0001_initial")]
    operations = [migrations.RunPython(create_residences, migrations.RunPython.noop)]
