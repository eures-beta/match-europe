from django.contrib import admin
from django.utils.translation import get_language
from eures_beta.occupations.catalog import occupation_index
from eures_beta.users.admin_base import BusinessAdmin
from .models import OccupationSkillSuggestion


@admin.register(OccupationSkillSuggestion)
class OccupationSkillSuggestionAdmin(BusinessAdmin):
    list_display = (
        'occupation_reference',
        'source_version',
        'method',
        'status',
        'updated_at',
    )
    exclude = (*BusinessAdmin.exclude, 'lease')

    @admin.display(description='ESCO', ordering='occupation_uri')
    def occupation_reference(self, obj):
        occupation = occupation_index().get(obj.occupation_uri)
        if occupation:
            labels = occupation['labels']
            return labels.get(get_language(), labels['en'])
        return f'{obj.method} · {obj.occupation_uri.rsplit("/", 1)[-1][:12]}'
