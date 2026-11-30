from io import BytesIO
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .models import RegistrationApplication, SupportingDocument
from .views import officer_required
from .workspace import reserve_parcel_writes

MAX_BYTES = 2_000_000


def scoped_application(user, reference):
    application = get_object_or_404(RegistrationApplication, reference=reference)
    reviewer = user.has_perm('cadastre.change_registrationapplication')
    if not reviewer and user.pk != application.submitted_by_id:
        raise PermissionDenied
    return application, reviewer


@never_cache
@officer_required
@require_http_methods(['GET', 'POST'])
def documents(request, reference):
    application, reviewer = scoped_application(request.user, reference)
    error = None
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'upload':
            if application.submitted_by_id != request.user.pk:
                raise PermissionDenied
            upload = request.FILES.get('document')
            data = upload.read(MAX_BYTES + 1) if upload else b''
            if not data.startswith(b'%PDF-') or not data.rstrip().endswith(b'%%EOF') or len(data) > MAX_BYTES:
                error = 'Choose a PDF file of at most 2 MB.'
            else:
                with transaction.atomic():
                    reserve_parcel_writes()
                    application.refresh_from_db()
                    if application.state != RegistrationApplication.State.PENDING:
                        error = 'Documents can only be added while the application is pending.'
                    elif application.documents.count() >= 8:
                        error = 'An application can hold up to eight supporting documents.'
                    else:
                        application.documents.create(filename=upload.name[:200], content=data,
                                                     uploaded_by=request.user)
        elif action in {SupportingDocument.State.ACCEPTED, SupportingDocument.State.REJECTED}:
            if not reviewer:
                raise PermissionDenied
            try:
                document = UUID(request.POST.get('document', ''))
            except ValueError as exc:
                raise Http404('Document not found.') from exc
            doc = get_object_or_404(application.documents.defer('content'), reference=document)
            note = request.POST.get('note', '').strip()
            if len(note) > 1000 or (action == SupportingDocument.State.REJECTED and not note):
                error = 'Provide a rejection reason and keep review notes under 1,000 characters.'
            elif not application.documents.filter(pk=doc.pk, state=SupportingDocument.State.PENDING).update(
                state=action, reviewed_by=request.user, reviewed_at=timezone.now(), review_note=note,
            ):
                error = 'This document has already been reviewed.'
        else:
            error = 'Choose a document action.'
        if error is None:
            return redirect('registry_documents', reference=reference)
    return render(request, 'registry_documents.html', {
        'application': application, 'documents': application.documents.defer('content').order_by('-uploaded_at'),
        'reviewer': reviewer, 'error': error,
        'can_upload': request.user.pk == application.submitted_by_id
        and application.state == RegistrationApplication.State.PENDING,
    }, status=400 if error else 200)


@never_cache
@officer_required
@require_safe
def download(request, reference, document):
    application, _ = scoped_application(request.user, reference)
    record = get_object_or_404(application.documents, reference=document)
    return FileResponse(BytesIO(bytes(record.content)), as_attachment=True,
                        filename=f'supporting-document-{record.reference}.pdf', content_type='application/pdf')
