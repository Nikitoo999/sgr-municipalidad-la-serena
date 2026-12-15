from django.core.management import call_command
from django.test import TestCase

from operaciones.management.commands.seed_metas_cargos import ITEMS_INTERNOS
from sgr_core.models import Position, PositionItemGoal, ProjectItem


class SeedMetasCargosTests(TestCase):
    def setUp(self):
        for code in ("CAR02", "CAR03", "CAR04", "CAR06", "CAR07"):
            Position.objects.create(code=code, name=f"Cargo {code}")
        self.configuracion_existente = ProjectItem.objects.create(
            code="MTX09",
            name="Nombre municipal vigente",
            requires_contact=True,
        )

    def test_seed_crea_reglas_internas_y_preserva_configuracion_existente(self):
        call_command("seed_metas_cargos", verbosity=0)

        self.configuracion_existente.refresh_from_db()
        self.assertEqual(self.configuracion_existente.name, "Informe de inventarios")
        self.assertTrue(self.configuracion_existente.requires_contact)
        for code in ITEMS_INTERNOS - {"MTX09"}:
            with self.subTest(code=code):
                self.assertFalse(ProjectItem.objects.get(code=code).requires_contact)

        configuracion_creada = ProjectItem.objects.get(code="MTX10")
        configuracion_creada.requires_contact = True
        configuracion_creada.save(update_fields=["requires_contact"])
        matriz_count = PositionItemGoal.objects.count()

        call_command("seed_metas_cargos", verbosity=0)

        configuracion_creada.refresh_from_db()
        self.assertTrue(configuracion_creada.requires_contact)
        self.assertEqual(PositionItemGoal.objects.count(), matriz_count)
