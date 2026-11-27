from uuid import uuid4

from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .floorplans import MAX_BYTES, MAX_PDF_PAGES, extract, place
from .geometry import project_geometry
from .models import BuildingStructure
from .views import officer_required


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
    confirmed = forms.BooleanField(label='I reviewed the boundary and both map control points')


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
    if request.method == 'POST' and request.POST.get('stage') == 'place':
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
            except ValidationError as error:
                placement.add_error(None, error)
            else:
                token = uuid4().hex
                request.session['floorplan_draft'] = {'token': token, 'building': building.pk, 'footprint': ring}
                request.session.pop('floorplan_upload', None)
                return redirect(f'{reverse("registry")}?floorplan={token}')
    elif request.method == 'POST':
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
        'upload': upload, 'placement': placement, 'extraction': extraction,
        'show_placement': extraction is not None or placement.is_bound, 'upload_token': upload_token,
    })
