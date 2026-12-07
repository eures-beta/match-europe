from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import BusinessAdmin, person_label
from .models import StaffDailyAvailability


@admin.register(StaffDailyAvailability)
class StaffDailyAvailabilityAdmin(BusinessAdmin):
    list_display = ('staff_name', 'day', 'present')
    list_filter = ('present', 'day')
    list_select_related = ('user',)
    ordering = ('-day', 'user_id')

    @admin.display(description=_('Adviser'), ordering='user__first_name')
    def staff_name(self, obj):
        return person_label(obj.user)
