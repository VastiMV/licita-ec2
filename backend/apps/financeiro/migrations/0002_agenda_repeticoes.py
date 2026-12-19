# Agenda a task `financeiro.manter_repeticoes` no Celery Beat (DatabaseScheduler)
# todo dia às 6h, horário de Brasília: as contas que se repetem ficam sempre
# com 12 meses lançados à frente. Mesmo padrão de
# apps/licitacoes/migrations/0007_agenda_sincronia_pncp.py.
from django.db import migrations

NOME = "Financeiro: manter contas que se repetem"


def criar_agendamento(apps, schema_editor):
    CrontabSchedule = apps.get_model("django_celery_beat", "CrontabSchedule")
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")

    horario, _ = CrontabSchedule.objects.get_or_create(
        minute="0",
        hour="6",
        day_of_week="*",
        day_of_month="*",
        month_of_year="*",
        timezone="America/Sao_Paulo",
    )
    PeriodicTask.objects.get_or_create(
        name=NOME,
        defaults={"task": "financeiro.manter_repeticoes", "crontab": horario},
    )


def remover_agendamento(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(name=NOME).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("financeiro", "0001_initial"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(criar_agendamento, remover_agendamento),
    ]
