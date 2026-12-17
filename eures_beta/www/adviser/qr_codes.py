import segno
from django import forms
from django.db.models import F
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from eures_beta.candidates.models import PartnerQRCode
from eures_beta.www.accounts.views import selected_language
from .offers import adviser_required


class PartnerForm(forms.ModelForm):
    class Meta:
        model = PartnerQRCode
        fields = ['partner']
        labels = {'partner': _('Partner')}
        widgets = {'partner': forms.TextInput(attrs={'class': 'form-control'})}


@never_cache
@adviser_required
@require_http_methods(['GET', 'POST'])
def dashboard(request):
    form = PartnerForm(request.POST if request.method == 'POST' else None)
    language = selected_language(request)
    if form.is_valid():
        form.save()
        return redirect(reverse('partner_qr_codes', query={'lang': language}))
    return render(
        request,
        'users/partner_qr_codes.html',
        {
            'dashboard_language': language,
            'qr_tab': True,
            'form': form,
            'codes': PartnerQRCode.objects.order_by('-created_at'),
        },
    )


@never_cache
@adviser_required
@require_GET
def png(request, pk):
    get_object_or_404(PartnerQRCode, pk=pk)
    target = request.build_absolute_uri(reverse('partner_qr_scan', args=[pk]))
    response = HttpResponse(content_type='image/png')
    if 'download' in request.GET:
        response['Content-Disposition'] = f'attachment; filename="qr-{pk}.png"'
    segno.make_qr(target).save(response, kind='png', scale=16)
    return response


@never_cache
@require_GET
def scan(request, pk):
    if not PartnerQRCode.objects.filter(pk=pk).update(scans=F('scans') + 1):
        raise Http404
    request.session['partner_qr'] = str(pk)
    return redirect(reverse('candidate_landing', query={'lang': 'fr'}))
