"""Review conservative changes to the set of active property volumes."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from shapely import union_all

from .geometry import project_geometry
from .models import LandParcel, PropertyRestructuring, RegistrationApplication, VerticalPropertyUnit
from .registration import digest, review
from .volumes import build_volume
from .workspace import reserve_parcel_writes

MAX_PROPERTIES = 8
CONSERVATION_TOLERANCE_M3 = 0.001


def validate_sources(sources, kind):
    count = len(sources)
    if not 1 <= count <= MAX_PROPERTIES or (kind == PropertyRestructuring.Kind.SUBDIVIDE) != (count == 1):
        raise ValidationError('Choose one source for subdivision or two to eight for merger.')
    if len({source.building_id for source in sources}) != 1:
        raise ValidationError('Source properties must belong to the same building.')
    for source in sources:
        if (source.state != RegistrationApplication.State.APPROVED or not source.unit_id
                or source.unit.superseded_by_id or source.passport_revoked_at
                or digest(source.passport) != source.passport_digest
                or source.amendments.filter(state=RegistrationApplication.State.APPROVED).exists()):
            raise ValidationError('Every source must be a current approved property with an intact, active passport.')
        unit = source.unit
        if (source.spatial_interests.filter(revoked_at__isnull=True).exists() or unit.ownerships.exists() or unit.disputes.exists() or unit.undivided_share_land_pct
                or unit.status != 'REGISTERED'):
            raise ValidationError('Sources with recorded rights, encumbrances or title restrictions require a separate rights review.')


def check_conservation(sources, results, building):
    parcel = building.parcel

    def project(footprint):
        return project_geometry(footprint, parcel.centroid_lng, parcel.centroid_lat)

    def bands(records):
        return [build_volume(record.footprint, record.lower, record.upper, project) for record in records]

    before, after = bands(sources), bands(results)
    elevations = sorted({z for group in before + after for band in group for z in (band.bottom, band.top)})
    difference = overlap = 0
    for bottom, top in zip(elevations, elevations[1:]):
        old = union_all([band.surface for group in before for band in group
                         if band.bottom <= bottom and top <= band.top])
        new = [band.surface for group in after for band in group if band.bottom <= bottom and top <= band.top]
        merged = union_all(new)
        difference += old.symmetric_difference(merged).area * (top - bottom)
        overlap += (sum(surface.area for surface in new) - merged.area) * (top - bottom)
    if overlap > CONSERVATION_TOLERANCE_M3:
        raise ValidationError(f'Replacement properties overlap by {overlap:.6f} m³.')
    if difference > CONSERVATION_TOLERANCE_M3:
        raise ValidationError(f'Replacements must conserve the source geometry. Difference: {difference:.6f} m³.')


@transaction.atomic
def review_restructuring(operation, reviewer, approve, note):
    reserve_parcel_writes()
    LandParcel.objects.filter(pk=operation.building.parcel_id).update(total_area_sqm=F('total_area_sqm'))
    operation.refresh_from_db()
    if operation.state != RegistrationApplication.State.PENDING:
        raise ValidationError('This proposal has already been reviewed.')
    if operation.submitted_by_id == reviewer.pk:
        raise ValidationError('A different reviewer must decide this proposal.')
    if approve:
        sources = list(operation.source_versions.select_related('unit').order_by('pk'))
        validate_sources(sources, operation.kind)
        results = [
            RegistrationApplication(building=operation.building, restructuring=operation,
                                    submitted_by=operation.submitted_by, **data)
            for data in operation.proposal
        ]
        check_conservation(sources, results, operation.building)
        VerticalPropertyUnit.objects.filter(pk__in=[source.unit_id for source in sources]).update(
            superseded_by=operation,
        )
        for result in results:
            result.save()
            review(result, reviewer, True, note)
    operation.state = RegistrationApplication.State.APPROVED if approve else RegistrationApplication.State.REJECTED
    operation.reviewed_by = reviewer
    operation.reviewed_at = timezone.now()
    operation.review_note = note
    operation.save(update_fields=['state', 'reviewed_by', 'reviewed_at', 'review_note'])


def lineage_successors(application):
    if application.unit_id and application.unit.superseded_by_id:
        return application.unit.superseded_by.results.order_by('pk')
    return RegistrationApplication.objects.none()
