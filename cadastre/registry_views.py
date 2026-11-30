import csv
from math import isfinite

from pyproj.enums import TransformDirection
from shapely.geometry import shape

from django import forms
from django.views.decorators.cache import never_cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError
from django.db.models import Avg, Count, F, Q
from django.db.models.functions import TruncMonth
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render, reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.timezone import template_localtime
from django.views.decorators.http import require_http_methods, require_safe

from .geometry import geographic_geometry, metric_transform, project_geometry
from .volumes import build_volume, horizontal_footprint, is_composite
from .models import PropertyRestructuring, RegistrationApplication, SpatialInterest
from .passport_pdf import render_passport_pdf
from .registration import digest, inspect, review, revoke_passport
from .restructuring import lineage_successors
from .views import officer_required


class FootprintJSONField(forms.JSONField):
    def prepare_value(self, value):
        if value is None or value == '':
            return ''
        return super().prepare_value(value)


class ApplicationForm(forms.ModelForm):
    floor_number = forms.IntegerField(min_value=-99, max_value=99)
    lower = forms.FloatField(min_value=-999, max_value=999, help_text='Metres relative to building plinth.')
    upper = forms.FloatField(min_value=-999, max_value=999, help_text='Metres relative to building plinth.')
    footprint = FootprintJSONField(
        label='Footprint',
        help_text='WGS84 coordinate ring or GeoJSON Polygon/MultiPolygon, including interior holes. Use elevation components for different footprints by height.',
        widget=forms.Textarea(attrs={'rows': 4}),
    )

    class Meta:
        model = RegistrationApplication
        fields = ('building', 'unit_number', 'floor_number', 'unit_type', 'footprint', 'lower', 'upper')
        help_texts = {'footprint': 'WGS84 coordinate ring or GeoJSON Polygon/MultiPolygon, including interior holes. Use elevation components for different footprints by height.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # JSONField serializes a missing footprint as the literal string "null"
        # in a textarea. Keep a fresh application editor empty and ready to draw.
        if not self.is_bound and not self.instance.pk and self.initial.get('footprint') in (None, 'null'):
            self.initial['footprint'] = ''


def preview_vertices(application, data):
    """Edit an uncommitted ring in the same metric CRS used by registry inspection."""
    footprint = application.footprint
    elevation = application.lower
    operation = data.get('vertex_operation', 'move' if 'move_vertex' in data else '')
    if is_composite(footprint):
        try:
            component = int(data.get('edit_component', 0))
            sections = footprint['components']
            if not isinstance(sections, list) or not 0 <= component < len(sections):
                raise ValueError
            section = sections[component]
            ring = section['footprint']
            elevation = section['lower']
        except (KeyError, TypeError, ValueError):
            if operation:
                raise ValidationError('Select a valid elevation component.')
            return None
    else:
        section = None
        ring = footprint
    if not isinstance(ring, list):
        if operation:
            raise ValidationError('3D vertex editing requires a simple coordinate ring.')
        return None
    if ring and ring[0] == ring[-1]:
        ring = ring[:-1]
    parcel = application.building.parcel
    transform = metric_transform(parcel.centroid_lng, parcel.centroid_lat)
    if operation:
        try:
            if operation not in {'move', 'insert', 'delete', 'translate', 'move_edge'}:
                raise ValueError
            if operation != 'translate':
                index = int(data['move_vertex'])
                if not 0 <= index < len(ring):
                    raise ValueError
            if operation in {'move', 'translate', 'move_edge'}:
                east, north = (float(data[key]) for key in ('east', 'north'))
                if not all(isfinite(v) and abs(v) <= 2000 for v in (east, north)):
                    raise ValueError
        except (KeyError, ValueError, OverflowError) as error:
            raise ValidationError('The vertex edit is outside the editable geometry.') from error
        ring = list(ring)
        if operation == 'delete':
            if len(ring) <= 3:
                raise ValidationError('A ring must retain at least three vertices.')
            del ring[index]
        elif operation == 'insert':
            geographic_geometry(ring)
            start = ring[index]
            end = ring[(index + 1) % len(ring)]
            ring.insert(index + 1, [(a + b) / 2 for a, b in zip(start, end)])
        elif operation in {'translate', 'move_edge'}:
            geographic_geometry(ring)
            indices = range(len(ring)) if operation == 'translate' else (index, (index + 1) % len(ring))
            for vertex in indices:
                x, y = transform.transform(*ring[vertex])
                ring[vertex] = list(transform.transform(x + east, y + north, direction=TransformDirection.INVERSE))
        else:
            ring[index] = list(transform.transform(east, north, direction=TransformDirection.INVERSE))
        if section is None:
            application.footprint = ring
        else:
            section['footprint'] = ring
    return ring, elevation, transform


def visible_applications(user):
    applications = RegistrationApplication.objects.all()
    if not user.has_perm('cadastre.change_registrationapplication'):
        applications = applications.filter(submitted_by=user)
    return applications


@never_cache
@officer_required
@require_http_methods(['GET'])
def analytics(request, download=False):
    now = timezone.localtime()
    start = now.replace(year=now.year - (now.month != 12), month=now.month % 12 + 1,
                        day=1, hour=0, minute=0, second=0, microsecond=0)
    groups = (
        visible_applications(request.user).filter(submitted_at__gte=start, submitted_at__lte=now)
        .annotate(month=TruncMonth('submitted_at'))
        .values('month', 'state')
        .annotate(count=Count('pk'), average_review=Avg(F('reviewed_at') - F('submitted_at')))
        .order_by('-month', 'state')
    )
    labels = dict(RegistrationApplication.State.choices)
    rows = [
        {
            'month': row['month'].strftime('%Y-%m'),
            'status': labels[row['state']],
            'count': row['count'],
            'average_hours': round(row['average_review'].total_seconds() / 3600, 2)
            if row['average_review'] is not None else None,
        }
        for row in groups
    ]
    if download:
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="registry-analytics.csv"'
        writer = csv.DictWriter(response, fieldnames=('month', 'status', 'count', 'average_hours'))
        writer.writeheader()
        writer.writerows(rows)
        return response
    return render(request, 'registry_analytics.html', {'rows': rows, 'start': start, 'end': now})


@officer_required
@require_http_methods(['GET', 'POST'])
def registry(request):
    previous = None
    if request.GET.get('amend'):
        try:
            previous = get_object_or_404(RegistrationApplication, reference=request.GET['amend'],
                                         state=RegistrationApplication.State.APPROVED, unit__isnull=False)
        except ValidationError as error:
            raise PermissionDenied from error
        if previous.submitted_by_id != request.user.pk and not request.user.has_perm('cadastre.change_registrationapplication'):
            raise PermissionDenied
        if previous.unit.superseded_by_id or previous.amendments.filter(
            state=RegistrationApplication.State.APPROVED
        ).exists():
            return redirect('registration_detail', reference=previous.reference)
    initial = {'building': request.GET.get('building')}
    draft = request.session.get('floorplan_draft')
    floorplan_token = request.GET.get('floorplan')
    if floorplan_token and (not draft or floorplan_token != draft['token']):
        message = 'This floor-plan draft expired. Open a new draft from the floor-plan importer.'
        if request.POST.get('preview') == '1':
            return JsonResponse({'error': message}, status=409)
        return HttpResponse(message, status=409)
    if draft and not previous and floorplan_token == draft['token']:
        initial.update(building=draft['building'], footprint=draft['footprint'])
        initial.update({key: draft[key] for key in ('lower', 'upper') if key in draft})
    if previous:
        initial = {field: getattr(previous, field) for field in ApplicationForm.Meta.fields}
        initial['building'] = previous.building_id
    form = ApplicationForm(request.POST if request.method == 'POST' else None, initial=initial)
    if previous:
        form.fields['building'].disabled = True
    preview = request.method == 'POST' and (
        request.POST.get('preview') == '1' or 'move_vertex' in request.POST or 'vertex_operation' in request.POST
    )
    if request.method == 'POST' and form.is_valid():
        application = form.save(commit=False)
        application.submitted_by = request.user
        application.previous = previous
        try:
            vertex_edit = preview_vertices(application, request.POST) if preview else None
            evidence = inspect(application)
            if vertex_edit:
                ring, elevation, transform = vertex_edit
                evidence['vertex_editor'] = {
                    'points': [transform.transform(*point) for point in ring],
                    'height': elevation - application.lower,
                }
                if 'move_vertex' in request.POST or request.POST.get('vertex_operation'):
                    evidence['edited_footprint'] = application.footprint
        except ValidationError as error:
            form.add_error(None, error)
        else:
            if preview:
                return JsonResponse(evidence)
            application.save()
            if draft and request.GET.get('floorplan') == draft['token']:
                request.session.pop('floorplan_draft', None)
                stack = request.session.get('floorplan_stack')
                if stack and stack['version'] == draft.get('stack_version'):
                    request.session.pop('floorplan_stack', None)
            return redirect('registration_detail', reference=application.reference)
    if preview:
        return JsonResponse({'error': ' '.join(str(message) for errors in form.errors.values() for message in errors)}, status=400)
    applications = list(visible_applications(request.user).select_related('building').order_by('-submitted_at')[:100])
    application_data = [
        {
            'unit': application.unit_number,
            'building': application.building.name,
            'state': application.state,
            'status': application.get_state_display(),
            'date': date_format(template_localtime(application.submitted_at), 'j M Y'),
            'url': reverse('registration_detail', args=[application.reference]),
        }
        for application in applications
    ]
    footprints = {building.pk: building.footprint_coords for building in form.fields['building'].queryset}
    return render(request, 'registry.html', {
        'form': form, 'applications': applications, 'application_data': application_data, 'footprints': footprints, 'previous': previous,
    })


@officer_required
@require_http_methods(['GET', 'POST'])
def detail(request, reference):
    application = get_object_or_404(
        RegistrationApplication.objects.select_related('building__parcel'), reference=reference,
    )
    can_review = request.user.has_perm('cadastre.change_registrationapplication')
    if not can_review and application.submitted_by_id != request.user.pk:
        raise PermissionDenied
    error = None
    if request.method == 'POST':
        if not can_review:
            raise PermissionDenied
        action = request.POST.get('action')
        note = request.POST.get('note', '').strip()
        if action not in {'approve', 'reject', 'revoke'} or len(note) > 2000 or (action != 'approve' and not note):
            error = 'Provide a reason for rejection or revocation. Limit notes to 2,000 characters.'
        else:
            try:
                if action == 'revoke':
                    revoke_passport(application, request.user, note)
                else:
                    review(application, request.user, action == 'approve', note)
            except ValidationError as exc:
                error = exc.messages[0]
            except IntegrityError:
                error = 'The registration conflicts with an existing record.'
            except OperationalError as exc:
                if 'locked' not in str(exc).lower():
                    raise
                error = 'Another registration is being reviewed. Retry this action.'
            else:
                return redirect('registration_detail', reference=reference)
    evidence = None
    snapshot = application.review_snapshot
    if snapshot is not None:
        evidence = snapshot.get('evidence')
    elif not (application.unit_id and application.unit.superseded_by_id):
        try:
            evidence = inspect(application)
        except ValidationError as exc:
            error = error or exc.messages[0]
    return render(request, 'registration_detail.html', {
        'application': application, 'evidence': evidence, 'error': error, 'can_review': can_review,
        'successor': successor(application),
        'lineage_successors': lineage_successors(application),
        'ownership_events': application.unit.ownership_events.all()[:100]
        if application.unit_id and request.user.has_perm('cadastre.view_propertyownership') else (),
        'versions': application.unit.registration_versions.filter(
            state=RegistrationApplication.State.APPROVED
        ).order_by('reviewed_at') if application.unit_id else (),
    })


def successor(application):
    return application.amendments.filter(state=RegistrationApplication.State.APPROVED).first()


def passport_volume(snapshot, origin=None):
    """Build the public preview only from the integrity-checked snapshot."""
    try:
        footprint = snapshot['footprint']
        bottom, top = snapshot['lower'], snapshot['upper']
        if is_composite(footprint):
            lower = min(part['lower'] for part in footprint['components'])
            upper = max(part['upper'] for part in footprint['components'])
        else:
            lower, upper = bottom, top
        if origin is None:
            center = shape(horizontal_footprint(footprint, lower, upper)).representative_point()
            origin = (center.x, center.y)
        bands = build_volume(footprint, lower, upper,
                             lambda value: project_geometry(value, *origin, extent=4000),
                             bottom - lower)
    except (KeyError, TypeError, ValueError, ValidationError):
        return None
    return {'bottom': bottom, 'sections': [band.as_dict() for band in bands], 'conflicts': []}


@never_cache
@officer_required
@require_safe
def timeline(request, reference):
    scoped = visible_applications(request.user)
    application = get_object_or_404(scoped.select_related('building__parcel', 'unit'), reference=reference)
    history = scoped.filter(unit_id=application.unit_id) if application.unit_id else scoped.filter(pk=application.pk)
    records = list(history.order_by('submitted_at', 'pk'))
    events = []
    versions = []
    parcel = application.building.parcel
    origin = (parcel.centroid_lng, parcel.centroid_lat)

    def add(at, label, note=''):
        if at:
            events.append({'at': at, 'label': label, 'note': note})

    for record in records:
        add(record.submitted_at, 'Application submitted', record.unit_number)
        add(record.reviewed_at, record.get_state_display(), record.unit_number)
        add(record.passport_revoked_at, 'Passport revoked', record.passport_revocation_reason)
        if record.state == RegistrationApplication.State.APPROVED and digest(record.passport) == record.passport_digest:
            geometry = passport_volume(record.passport, origin)
            if geometry:
                versions.append({
                    'label': f"Version {record.passport.get('version', '—')} · {record.passport.get('identifier', '')}",
                    'geometry': geometry,
                })

    if request.user.has_perm('cadastre.view_spatialinterest'):
        for interest in SpatialInterest.objects.filter(registration__in=history).defer('footprint'):
            add(interest.recorded_at, 'Spatial interest recorded', interest.get_kind_display())
            add(interest.revoked_at, 'Spatial interest revoked', interest.get_kind_display())
    if application.unit_id and request.user.has_perm('cadastre.view_propertyownership'):
        for entry in application.unit.ownership_events.defer('before', 'after'):
            add(entry.recorded_at, 'Ownership record changed', entry.action)
    operations = PropertyRestructuring.objects.filter(
        Q(source_versions__in=history) | Q(results__in=history),
    ).distinct()
    if not request.user.has_perm('cadastre.change_registrationapplication'):
        operations = operations.filter(submitted_by=request.user)
    for operation in operations:
        add(operation.submitted_at, f'{operation.get_kind_display()} proposed')
        add(operation.reviewed_at, f'{operation.get_kind_display()} · {operation.get_state_display()}')

    return render(request, 'property_timeline.html', {
        'application': application, 'versions': versions,
        'events': sorted(events, key=lambda event: event['at'], reverse=True),
    })


@never_cache
@require_http_methods(['GET'])
def passport(request, reference, download=False):
    application = get_object_or_404(
        RegistrationApplication, reference=reference, state=RegistrationApplication.State.APPROVED,
    )
    intact = digest(application.passport) == application.passport_digest
    replacement = successor(application)
    replacements = lineage_successors(application)
    active = intact and not (application.passport_revoked_at or replacement or replacements)
    verification_url = request.build_absolute_uri(reverse('property_passport', args=[reference]))
    if download:
        if not active:
            raise Http404('No active passport PDF is available.')
        content = render_passport_pdf(application.passport, application.passport_digest, verification_url)
        response = HttpResponse(content, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="bhu3d-passport-{reference}.pdf"'
        return response
    preview = passport_volume(application.passport) if active else None
    return render(request, 'property_passport.html', {
        'revoked_at': application.passport_revoked_at,
        'successor': replacement,
        'lineage_successors': replacements,
        'source_passports': application.restructuring.source_versions.all() if application.restructuring_id else (),
        'snapshot': application.passport, 'digest': application.passport_digest,
        'intact': intact, 'preview': preview,
        'verification_url': verification_url, 'pdf_reference': reference,
    })
