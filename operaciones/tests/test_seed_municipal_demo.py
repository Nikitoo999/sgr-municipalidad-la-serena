import shutil
import tempfile

from django.core.management import call_command
from django.test import TestCase, override_settings

from operaciones.models import Activity, Attention, Evidence, Neighbor, Task, TubeEntry
from operaciones.models import Employee, EmployeeFeedback
from sgr_core.models import CommunityOrganization, Delegation, Period


MEDIA_TMP = tempfile.mkdtemp(prefix="sgr_municipal_seed_")


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class MunicipalDemoSeedTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, MEDIA_TMP, ignore_errors=True)

    def test_seed_municipal_controlado_es_idempotente(self):
        names = (
            "Avenida del Mar", "Centro", "La Antena-La Florida",
            "Las Compañías", "La Pampa", "Rural",
        )
        for index, name in enumerate(names, start=1):
            Delegation.objects.create(name=name, code=f"DEM0{index}")

        call_command("seed_municipal_demo", verbosity=0)
        call_command("seed_municipal_demo", verbosity=0)

        self.assertEqual(Delegation.objects.filter(deleted_at__isnull=True).count(), 6)
        self.assertEqual(Employee.objects.filter(user__username__startswith="municipal_demo_").count(), 35)
        self.assertGreaterEqual(Neighbor.objects.filter(identifier__startswith="NBR-DEMO-").count(), 150)
        self.assertGreaterEqual(CommunityOrganization.objects.filter(name__contains="DEMO").count(), 60)
        self.assertGreaterEqual(Attention.objects.filter(description__contains="demostración").count(), 250)
        self.assertGreaterEqual(Task.objects.filter(title__contains="DEMO").count(), 120)
        self.assertGreaterEqual(TubeEntry.objects.filter(channel=TubeEntry.Channel.LETTERS).count(), 40)
        self.assertGreaterEqual(Activity.objects.filter(name__contains="demostración").count(), 150)
        self.assertGreaterEqual(Evidence.objects.count(), 150)
        self.assertGreaterEqual(
            EmployeeFeedback.objects.filter(
                employee__user__username__startswith="municipal_demo_",
            ).count(),
            40,
        )
        self.assertGreaterEqual(Period.objects.filter(deleted_at__isnull=True).count(), 3)
