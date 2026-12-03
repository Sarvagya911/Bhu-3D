from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Permission
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST


def superuser_required(view):
    @login_required(login_url='/officer-login/')
    def protected(request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return protected


class StaffCreationForm(UserCreationForm):
    email = forms.EmailField(required=False)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ('username', 'email')

    def clean_username(self):
        username = self.cleaned_data['username']
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('This username is already in use.')
        return username


@superuser_required
def staff_accounts(request):
    form = StaffCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            staff = form.save(commit=False)
            staff.is_staff = True
            staff.is_superuser = False
            staff.save()
            staff.user_permissions.set(Permission.objects.filter(content_type__app_label='cadastre'))
        messages.success(request, f'Staff account {staff.username} created. Share the password privately.')
        return redirect('staff_accounts')
    accounts = get_user_model().objects.filter(is_staff=True, is_superuser=False).order_by('username')
    return render(request, 'staff_accounts.html', {'form': form, 'accounts': accounts})


@superuser_required
@require_POST
def delete_staff_account(request, user_id):
    staff = get_object_or_404(get_user_model(), pk=user_id, is_staff=True, is_superuser=False)
    if request.POST.get('confirm_username') != staff.username:
        messages.error(request, 'Type the staff username to confirm removal.')
    else:
        username = staff.username
        try:
            staff.delete()
            messages.success(request, f'Staff account {username} removed.')
        except ProtectedError:
            # Keep the author/reviewer identity on protected registration records.
            staff.is_active = False
            staff.is_staff = False
            staff.user_permissions.clear()
            staff.save(update_fields=['is_active', 'is_staff'])
            messages.success(request, f'Staff access for {username} removed; the account record was retained for audit history.')
    return redirect('staff_accounts')
