from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .geometry import project_geometry
from .models import RegistrationApplication, SpatialInterest
from .volumes import build_volume, intersect_volumes, volume_of
from .workspace import reserve_parcel_writes


@transaction.atomic
def record_interest(registration, actor, values):
    reserve_parcel_writes()
    registration.refresh_from_db()
    if (registration.state != RegistrationApplication.State.APPROVED or not registration.unit_id
            or registration.unit.superseded_by_id or registration.passport_revoked_at
            or registration.amendments.filter(state=RegistrationApplication.State.APPROVED).exists()):
        raise ValidationError('An interest requires a current approved property with an active passport.')
    parcel = registration.building.parcel

    def project(footprint):
        return project_geometry(footprint, parcel.centroid_lng, parcel.centroid_lat)

    if values['kind'] in {SpatialInterest.Kind.COMMON_AREA, SpatialInterest.Kind.ACCESS} and values['exclusive']:
        raise ValidationError('Common areas and shared access must have shared occupancy.')
    proposal = build_volume(values['footprint'], values['lower'], values['upper'], project)
    host = build_volume(registration.footprint, registration.lower, registration.upper, project)
    intersection = intersect_volumes(proposal, host)
    if not intersection or volume_of(proposal) - intersection['volume'] > 0.001:
        raise ValidationError('The interest must lie within the approved property volume.')
    active = registration.spatial_interests.filter(revoked_at__isnull=True)
    if active.filter(instrument_reference__iexact=values['instrument_reference'], kind=values['kind']).exists():
        raise ValidationError('An active interest of this kind already uses that instrument reference.')
    if not values['exclusive']:
        active = active.filter(exclusive=True)
    for existing in active:
        existing_volume = build_volume(existing.footprint, existing.lower, existing.upper, project)
        if intersect_volumes(proposal, existing_volume):
            raise ValidationError(f'The volume overlaps incompatible interest {existing.reference}.')
    return registration.spatial_interests.create(recorded_by=actor, **values)


@transaction.atomic
def revoke_interest(registration, reference, actor, reason):
    reserve_parcel_writes()
    updated = registration.spatial_interests.filter(reference=reference, revoked_at__isnull=True).update(
        revoked_at=timezone.now(), revoked_by=actor, revocation_reason=reason,
    )
    if not updated:
        raise ValidationError('Choose an active interest on this property.')
