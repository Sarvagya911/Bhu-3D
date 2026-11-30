from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .interests import record_interest, revoke_interest
from .models import RegistrationApplication, SpatialInterest
from .views import officer_required


class InterestForm(forms.ModelForm):
    lower = forms.FloatField(min_value=-999, max_value=999)
    upper = forms.FloatField(min_value=-999, max_value=999)

    class Meta:
        model = SpatialInterest
        fields = ('kind', 'instrument_reference', 'exclusive', 'lower', 'upper', 'footprint')
        widgets = {'footprint': forms.Textarea(attrs={'rows': 5})}
        help_texts = {'footprint': 'A registry-format WGS84 boundary or composite volume.'}


class RevocationForm(forms.Form):
    reference = forms.UUIDField()
    reason = forms.CharField(max_length=2000)


@officer_required
@require_http_methods(['GET', 'POST'])
def spatial_interests(request, reference):
    if not request.user.has_perm('cadastre.view_spatialinterest'):
        raise PermissionDenied
    application = get_object_or_404(RegistrationApplication, reference=reference,
                                    state=RegistrationApplication.State.APPROVED)
    can_add = request.user.has_perm('cadastre.add_spatialinterest')
    can_revoke = request.user.has_perm('cadastre.change_spatialinterest')
    action = request.POST.get('action')
    form = InterestForm(request.POST if action == 'record' else None, initial={
        'lower': application.lower, 'upper': application.upper, 'footprint': application.footprint,
    })
    error = None
    if request.method == 'POST':
        try:
            if action == 'record' and can_add:
                if form.is_valid():
                    record_interest(application, request.user, form.cleaned_data)
                    return redirect('spatial_interests', reference=reference)
            elif action == 'revoke' and can_revoke:
                revocation = RevocationForm(request.POST)
                if not revocation.is_valid():
                    raise ValidationError('Select an interest and enter a revocation reason of up to 2,000 characters.')
                revoke_interest(application, actor=request.user, **revocation.cleaned_data)
                return redirect('spatial_interests', reference=reference)
            else:
                raise PermissionDenied
        except ValidationError as exc:
            error = ' '.join(exc.messages)
        except OperationalError as exc:
            if 'locked' not in str(exc).lower():
                raise
            error = 'Another spatial change is being processed. Retry this action.'
    return render(request, 'spatial_interests.html', {
        'application': application, 'form': form, 'error': error, 'can_add': can_add, 'can_revoke': can_revoke,
        'interests': application.spatial_interests.select_related('recorded_by', 'revoked_by'),
    })
