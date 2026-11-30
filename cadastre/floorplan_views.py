from uuid import uuid4

from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .floorplans import MAX_BYTES, MAX_PDF_PAGES, extract, place
from .geometry import project_geometry, validate_bounds
from .models import BuildingStructure
from .views import officer_required
from .volumes import MAX_COMPONENTS


class UploadForm(forms.Form):
    image = forms.FileField(
        label='Floor-plan file (PNG, JPEG or PDF)',
        widget=forms.ClearableFileInput(attrs={'accept': 'image/png,image/jpeg,application/pdf'}),
    )
    page = forms.IntegerField(
        label='PDF page', min_value=1, max_value=MAX_PDF_PAGES, required=False, initial=1,
        help_text='Upload the file again to process a different page.',
    )


class PlacementForm(forms.Form):
    building = forms.ModelChoiceField(queryset=BuildingStructure.objects.select_related('parcel'))
    boundary = forms.JSONField(widget=forms.Textarea(attrs={'rows': 4}),
                               help_text='Edit the proposed pixel vertices, or draw a replacement boundary.')
    pixel_a = forms.JSONField(label='Image control point A (x, y)')
    pixel_b = forms.JSONField(label='Image control point B (x, y)')
    longitude_a = forms.FloatField(min_value=-180, max_value=180)
    latitude_a = forms.FloatField(min_value=-85, max_value=85)
    longitude_b = forms.FloatField(min_value=-180, max_value=180)
    latitude_b = forms.FloatField(min_value=-85, max_value=85)
    lower = forms.FloatField(label='Level lower elevation (m)', min_value=-999, max_value=999, required=False)
    upper = forms.FloatField(label='Level upper elevation (m)', min_value=-999, max_value=999, required=False)
    confirmed = forms.BooleanField(label='I reviewed the boundary and both map control points')


def save_stack(session, stack, components):
    draft = session.get('floorplan_draft')
    if draft and draft.get('stack_version'):
        session.pop('floorplan_draft', None)
    if components:
        session['floorplan_stack'] = {
            **stack, 'version': uuid4().hex,
            'components': sorted(components, key=lambda part: part['lower']),
        }
    else:
        session.pop('floorplan_stack', None)


def level_index(stack, version, value):
    if not stack or version != stack['version']:
        raise ValidationError('The reviewed stack changed. Reload before editing that level.')
    try:
        index = int(value)
    except (TypeError, ValueError):
        index = -1
    if not 0 <= index < len(stack['components']):
        raise ValidationError('Choose an existing reviewed level.')
    return index


@never_cache
@officer_required
@require_http_methods(['GET', 'POST'])
def floorplan(request):
    length = request.META.get('CONTENT_LENGTH') or '0'
    if request.method == 'POST' and (not length.isdigit() or int(length) > MAX_BYTES + 65536):
        return HttpResponse('Request is too large for floor-plan import.', status=413)
    upload = UploadForm()
    placement = PlacementForm()
    extraction = None
    upload_token = ''
    stack = request.session.get('floorplan_stack')
    stage = request.POST.get('stage')
    stack_error = None
    if request.method == 'POST' and stage == 'clear-stack':
        save_stack(request.session, stack, [])
        return redirect('floorplan')
    if request.method == 'POST' and stage == 'remove-level':
        try:
            index = level_index(stack, request.POST.get('stack_version'), request.POST.get('level'))
        except ValidationError as error:
            stack_error = error.messages[0]
        else:
            parts = list(stack['components'])
            del parts[index]
            save_stack(request.session, stack, parts)
            return redirect('floorplan')
    if request.method == 'POST' and stage == 'open-stack':
        if not stack:
            return redirect('floorplan')
        components = stack['components']
        token = uuid4().hex
        request.session['floorplan_draft'] = {
            'token': token, 'building': stack['building'], 'stack_version': stack['version'],
            'footprint': {'type': 'CompositeVolume', 'components': components},
            'lower': min(part['lower'] for part in components),
            'upper': max(part['upper'] for part in components),
        }
        return redirect(f'{reverse("registry")}?floorplan={token}')
    if request.method == 'POST' and stage == 'place':
        placement = PlacementForm(request.POST)
        uploaded = request.session.get('floorplan_upload')
        upload_token = request.POST.get('upload_token', '')
        if not uploaded or upload_token != uploaded['token']:
            placement.add_error(None, 'Upload this plan again before placing a boundary.')
        elif placement.is_valid():
            data = placement.cleaned_data
            building = data['building']
            parcel = building.parcel
            try:
                ring = place(data['boundary'], data['pixel_a'], data['pixel_b'],
                             (data['longitude_a'], data['latitude_a']),
                             (data['longitude_b'], data['latitude_b']), *uploaded['dimensions'])
                origin = (parcel.centroid_lng, parcel.centroid_lat)
                if project_geometry(ring, *origin).difference(
                    project_geometry(building.footprint_coords, *origin)
                ).area > 0.0001:
                    raise ValidationError('The placed boundary extends outside the selected building.')
                if request.POST.get('destination') == 'stack':
                    lower, upper = data['lower'], data['upper']
                    if lower is None or upper is None:
                        raise ValidationError('Enter lower and upper elevations before adding the reviewed level.')
                    validate_bounds(lower, upper)
                    if stack and building.pk != stack['building']:
                        raise ValidationError('Calibrate every stacked level against the same building.')
                    parts = list(stack['components']) if stack else []
                    replacement = request.POST.get('replace_level', '')
                    if replacement:
                        index = level_index(stack, request.POST.get('stack_version'), replacement)
                        del parts[index]
                    if len(parts) >= MAX_COMPONENTS:
                        raise ValidationError(f'Stack up to {MAX_COMPONENTS} reviewed levels.')
                    if any(max(lower, part['lower']) < min(upper, part['upper']) for part in parts):
                        raise ValidationError('Stacked levels must use non-overlapping elevation ranges.')
                    save_stack(request.session, {'building': building.pk, 'building_name': building.name},
                               [*parts, {'lower': lower, 'upper': upper, 'footprint': ring}])
                    request.session.pop('floorplan_upload', None)
                    return redirect('floorplan')
            except ValidationError as error:
                placement.add_error(None, error)
            else:
                token = uuid4().hex
                request.session['floorplan_draft'] = {'token': token, 'building': building.pk, 'footprint': ring}
                request.session.pop('floorplan_upload', None)
                return redirect(f'{reverse("registry")}?floorplan={token}')
    elif request.method == 'POST' and stage != 'remove-level':
        request.session.pop('floorplan_upload', None)
        upload = UploadForm(request.POST, request.FILES)
        if upload.is_valid():
            try:
                extraction = extract(upload.cleaned_data['image'], upload.cleaned_data['page'] or 1)
            except ValidationError as error:
                upload.add_error('image', error)
            else:
                upload_token = uuid4().hex
                request.session['floorplan_upload'] = {
                    'token': upload_token, 'dimensions': [extraction['width'], extraction['height']],
                }
    return render(request, 'floorplan.html', {
        'stack': stack, 'stack_error': stack_error,
        'upload': upload, 'placement': placement, 'extraction': extraction,
        'show_placement': extraction is not None or placement.is_bound, 'upload_token': upload_token,
    })
