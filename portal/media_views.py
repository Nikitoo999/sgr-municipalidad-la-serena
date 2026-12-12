"""Entrega de archivos de evidencia con autorización por usuario y delegación."""

from django.conf import settings
from django.http import Http404

from operaciones.models import Evidence, TubeEntry
from portal.api.files import evidence_storage_name, protected_file_response
from portal.api.policies import entry_in_mobile_scope


def protected_evidence_media(request, path):
    if not request.user.is_authenticated:
        raise Http404

    if path.startswith("evidencias/"):
        evidence = Evidence.alive.filter(file=path).select_related("activity__task").first()
        if evidence is None:
            legacy_url = f"{settings.MEDIA_URL}{path}"
            evidence = Evidence.alive.filter(
                image_url=legacy_url,
            ).select_related("activity__task").first()
        if evidence is None:
            raise Http404
        entry = TubeEntry.alive.filter(
            source_task_id=evidence.activity.task_id,
            source_task__deleted_at__isnull=True,
        ).first()
        if entry is None or not entry_in_mobile_scope(request, entry):
            raise Http404
        name = evidence_storage_name(evidence)
    elif path.startswith("tubos/"):
        entry = TubeEntry.alive.filter(
            proof_image=path,
            source_task__deleted_at__isnull=True,
        ).first()
        if entry is None or not entry_in_mobile_scope(request, entry):
            raise Http404
        name = path
    else:
        raise Http404

    response = protected_file_response(name)
    if response is None:
        raise Http404
    return response
