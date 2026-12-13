from django.test import TestCase, override_settings
from django.urls import reverse

from operaciones.models import Attention, Neighbor, TubeEntry
from portal.tests.helpers import (
    DEMO_PASSWORD,
    TEST_STORAGES,
    ensure_roles,
    make_delegation,
    make_employee,
)
from sgr_core.models import AttentionSubtype, AttentionType


@override_settings(STORAGES=TEST_STORAGES)
class AttentionDerivationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = ensure_roles()
        cls.delegation = make_delegation("Centro", "DER01")
        cls.coordinator = make_employee(
            "coordinador_derivacion",
            "10.000.501-7",
            cls.delegation,
            roles["ROL02"],
            first_name="Coordinadora",
            last_name="Municipal",
        )
        cls.coordinator.authorized_delegations.add(cls.delegation)
        attention_type = AttentionType.objects.create(code="DER-T", name="Territorial")
        subtype = AttentionSubtype.objects.create(
            code="DER-S",
            name="Visita requerida",
            attention_type=attention_type,
        )
        neighbor = Neighbor.objects.create(
            identifier="11.000.501-1",
            full_name="Vecina de Prueba",
            phone="+56911110501",
        )
        cls.attention = Attention.objects.create(
            neighbor=neighbor,
            delegation=cls.delegation,
            attention_type=attention_type,
            attention_subtype=subtype,
            description="Requiere inspección territorial y asignación de seguimiento.",
            responsible=cls.coordinator.user,
            status=Attention.AttentionStatus.IN_PROGRESS,
        )

    def setUp(self):
        self.client.login(
            username=self.coordinator.user.username,
            password=DEMO_PASSWORD,
        )

    def test_derivacion_es_persistente_e_idempotente(self):
        url = reverse("attention_derive", args=[self.attention.pk])

        first = self.client.post(url)
        self.assertEqual(first.status_code, 302)
        entry = TubeEntry.objects.get(source_attention=self.attention)
        self.assertEqual(entry.delegation, self.delegation)
        self.assertEqual(entry.channel, TubeEntry.Channel.DELEGATION)
        self.assertEqual(entry.requester, "Vecina de Prueba")
        self.assertEqual(entry.responsible.delegation, self.delegation)

        second = self.client.post(url)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(TubeEntry.objects.filter(source_attention=self.attention).count(), 1)

    def test_atencion_resuelta_no_se_deriva(self):
        self.attention.status = Attention.AttentionStatus.RESOLVED
        self.attention.save(update_fields=["status"])

        response = self.client.post(reverse("attention_derive", args=[self.attention.pk]))

        self.assertEqual(response.status_code, 302)
        self.assertFalse(TubeEntry.objects.filter(source_attention=self.attention).exists())
