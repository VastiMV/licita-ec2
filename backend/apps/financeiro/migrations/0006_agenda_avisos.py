# Agenda a task `financeiro.avisos` no Celery Beat (DatabaseScheduler) todo
# dia às 7h50, horário de Brasília — antes da sincronia do Portal (8h10).
# Mesmo padrão de 0002_agenda_repeticoes (GEN-111).
from django.db import migrations

NOME = "Financeiro: avisos (vencimentos, atrasos, descasamentos)"


def criar_agendamento(apps, schema_editor):
    CrontabSchedule = apps.get_model("django_celery_beat", "CrontabSchedule")
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")

    horario, _ = CrontabSchedule.objects.get_or_create(
        minute="50",
        hour="7",
        day_of_week="*",
        day_of_month="*",
        month_of_year="*",
        timezone="America/Sao_Paulo",
    )
    PeriodicTask.objects.get_or_create(
        name=NOME,
        defaults={"task": "financeiro.avisos", "crontab": horario},
    )


def remover_agendamento(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(name=NOME).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("financeiro", "0005_seguranca_conferencia"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(criar_agendamento, remover_agendamento),
    ]
