from io import BytesIO

import segno
from PIL import Image, ImageOps
from django.conf import settings
from django import forms
from django.db.models import F
from django.http import HttpResponse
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
        fields = ['partner', 'language']
        labels = {'partner': _('Partner'), 'language': _('Destination language')}
        widgets = {
            'language': forms.Select(attrs={'class': 'form-select'}),
            'partner': forms.TextInput(attrs={'class': 'form-control'}),
        }


@never_cache
@adviser_required
@require_http_methods(['GET', 'POST'])
def dashboard(request):
    form = PartnerForm(request.POST if request.method == 'POST' else None)
    language = selected_language(request)
    if form.is_valid():
        code = form.save(commit=False)
        code.created_by = request.user
        code.save()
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
    # High error correction and a small centred logo leave the quiet zone intact.
    buffer = BytesIO()
    segno.make_qr(target, error='h').save(buffer, kind='png', scale=16)
    with Image.open(buffer) as symbol:
        image = symbol.convert('RGB')
    with Image.open(
        settings.APPS_DIR / 'static/employer/assets/match-europe-logo.png'
    ) as logo:
        side = image.width // 6
        badge = ImageOps.expand(
            logo.resize((side, side), Image.Resampling.LANCZOS), border=12, fill='white'
        )
    offset = (image.width - badge.width) // 2
    image.paste(badge, (offset, offset))
    image.save(response, format='PNG')
    return response


@never_cache
@require_GET
def scan(request, pk):
    code = get_object_or_404(PartnerQRCode, pk=pk)
    PartnerQRCode.objects.filter(pk=pk).update(scans=F('scans') + 1)
    request.session['partner_qr'] = str(pk)
    return redirect(reverse('candidate_landing', query={'lang': code.language}))
