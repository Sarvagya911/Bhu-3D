import json
from uuid import UUID

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .models import PropertyRestructuring, RegistrationApplication
from .registry_views import ApplicationForm
from .restructuring import MAX_PROPERTIES, check_conservation, review_restructuring, validate_sources
from .views import officer_required


class SourceChoice(forms.ModelMultipleChoiceField):
    def label_from_instance(self, record):
        return f'{record.building.name} · {record.unit_number} · {record.passport.get("identifier", "")}'


class RestructuringForm(forms.Form):
    kind = forms.ChoiceField(choices=PropertyRestructuring.Kind.choices)
    sources = SourceChoice(queryset=RegistrationApplication.objects.none())
    proposal = forms.CharField(
        label='Replacement properties (JSON)', max_length=200_000, widget=forms.Textarea(attrs={'rows': 12}),
        help_text='Supply a JSON array. Each replacement needs unit_number, floor_number, unit_type, '
                  'lower, upper and footprint, using the registry geometry format.',
    )
    reason = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, sources, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['sources'].queryset = sources

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        sources = list(data['sources'])
        validate_sources(sources, data['kind'])
        try:
            raw = json.loads(data['proposal'])
        except (ValueError, RecursionError) as error:
            raise ValidationError('Enter a valid JSON array of replacement properties.') from error
        is_split = data['kind'] == PropertyRestructuring.Kind.SUBDIVIDE
        if not isinstance(raw, list) or not (2 <= len(raw) <= MAX_PROPERTIES if is_split else len(raw) == 1):
            raise ValidationError('Supply two to eight replacements for subdivision or one for merger.')
        building = sources[0].building
        results = []
        for index, record in enumerate(raw, 1):
            if not isinstance(record, dict):
                raise ValidationError(f'Replacement {index} must be a JSON object.')
            form = ApplicationForm({**record, 'building': building.pk, 'footprint': json.dumps(record.get('footprint'))})
            if not form.is_valid():
                errors = ' '.join(f'{field}: {", ".join(messages)}' for field, messages in form.errors.items())
                raise ValidationError(f'Replacement {index}. {errors}')
            values = {key: value for key, value in form.cleaned_data.items() if key != 'building'}
            results.append(RegistrationApplication(building=building, **values))
        if len({result.unit_number.casefold() for result in results}) != len(results):
            raise ValidationError('Replacement unit numbers must be distinct.')
        check_conservation(sources, results, building)
        data['proposal'] = [{key: getattr(result, key) for key in ApplicationForm.Meta.fields if key != 'building'}
                            for result in results]
        data['building'] = building
        return data


@officer_required
@require_http_methods(['GET', 'POST'])
def restructurings(request):
    reviewer = request.user.has_perm('cadastre.change_registrationapplication')
    sources = RegistrationApplication.objects.filter(
        state=RegistrationApplication.State.APPROVED, unit__isnull=False, unit__superseded_by__isnull=True,
        passport_revoked_at__isnull=True,
    ).exclude(amendments__state=RegistrationApplication.State.APPROVED).select_related('building')
    operations = PropertyRestructuring.objects.select_related('building').order_by('-submitted_at')
    if not reviewer:
        sources = sources.filter(submitted_by=request.user)
        operations = operations.filter(submitted_by=request.user)
    source = None
    if request.method == 'GET':
        try:
            reference = request.GET.get('source')
            source = sources.filter(reference=UUID(reference)).first() if reference else sources.first()
        except ValueError:
            pass
    initial = {}
    if source:
        example = {field: getattr(source, field) for field in ApplicationForm.Meta.fields if field != 'building'}
        initial = {'sources': [source.pk], 'proposal': json.dumps([example], indent=2)}
    form = RestructuringForm(request.POST if request.method == 'POST' else None, sources=sources, initial=initial)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            operation = PropertyRestructuring.objects.create(
                building=data['building'], kind=data['kind'], reason=data['reason'],
                proposal=data['proposal'], submitted_by=request.user,
            )
            operation.source_versions.set(data['sources'])
        return redirect('restructuring_detail', reference=operation.reference)
    return render(request, 'restructuring_list.html', {'form': form, 'operations': operations[:100]})


@officer_required
@require_http_methods(['GET', 'POST'])
def restructuring_detail(request, reference):
    operation = get_object_or_404(PropertyRestructuring.objects.select_related('building'), reference=reference)
    reviewer = request.user.has_perm('cadastre.change_registrationapplication')
    if not reviewer and operation.submitted_by_id != request.user.pk:
        raise PermissionDenied
    can_review = reviewer and request.user.pk != operation.submitted_by_id
    error = None
    if request.method == 'POST':
        if not can_review:
            raise PermissionDenied
        action = request.POST.get('action')
        note = request.POST.get('note', '').strip()
        if action not in {'approve', 'reject'} or len(note) > 2000 or (action == 'reject' and not note):
            error = 'Choose a decision and supply a reason for rejection. Notes are limited to 2,000 characters.'
        else:
            try:
                review_restructuring(operation, request.user, action == 'approve', note)
            except ValidationError as exc:
                error = ' '.join(exc.messages)
            except IntegrityError:
                error = 'A replacement conflicts with an existing record.'
            except OperationalError as exc:
                if 'locked' not in str(exc).lower():
                    raise
                error = 'Another change is being reviewed for this parcel. Retry the decision.'
            else:
                return redirect('restructuring_detail', reference=reference)
    return render(request, 'restructuring_detail.html', {
        'operation': operation, 'can_review': can_review, 'error': error,
    })
