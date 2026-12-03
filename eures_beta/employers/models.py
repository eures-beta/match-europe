import uuid
from .offer_requirements import validate_requirements
from .profile import RESPONSE_COVERAGE, RESPONSE_TIME
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class JobOffer(models.Model):
    """Employer-owned offers, optionally deposited by advisers; contact grants no access."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='owned_job_offers',
        limit_choices_to={'kind': 'employer'},
    )
    search_started_at = models.DateTimeField(null=True, blank=True, editable=False)
    phone_confirmed_on = models.DateField(null=True, blank=True, editable=False)
    phone_recorded_at = models.DateTimeField(null=True, blank=True, editable=False)
    phone_confirmed_revision = models.PositiveIntegerField(
        null=True, blank=True, editable=False
    )
    confirmed_by_adviser = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='confirmed_employer_offers',
        limit_choices_to={'kind': 'adviser'},
        editable=False,
    )
    duplicated_from = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='duplicates',
        editable=False,
    )

    @property
    def search_write_blocked(self):
        return bool(self.search_started_at)

    session_key = models.CharField(max_length=64, db_index=True)
    contact = models.JSONField(default=dict)
    adviser = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='advised_job_offers',
    )
    preparation_agreed_at = models.DateTimeField()
    source_kind = models.CharField(max_length=10)
    source_url = models.URLField(max_length=2048, blank=True)
    data = models.JSONField(default=dict)
    structured_requirements = models.JSONField(
        default=dict, blank=True, validators=[validate_requirements]
    )
    conversation_topics = models.JSONField(default=dict, blank=True, editable=False)
    validated_at = models.DateTimeField(null=True)
    initial_sent_at = models.DateTimeField(null=True)
    synced_at = models.DateTimeField(null=True)
    sandbox_response = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        if self.employer_id and self.employer.kind != 'employer':
            raise ValidationError({'employer': _('An employer account is required.')})
        if self.adviser_id and self.adviser.kind != 'adviser':
            raise ValidationError({'adviser': _('An adviser account is required.')})
        if self.confirmed_by_adviser_id and self.confirmed_by_adviser.kind != 'adviser':
            raise ValidationError(
                {'confirmed_by_adviser': _('An adviser account is required.')}
            )
        self.contact = {
            key: value for key, value in self.contact.items() if key != 'email'
        }
        validate_requirements(self.structured_requirements)
        return super().save(*args, **kwargs)

    class Meta:
        verbose_name = _('Job offer')
        verbose_name_plural = _('Job offers')


class EmployerProfile(models.Model):
    """Personal employer account profile."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='employer_profile',
        limit_choices_to={'kind': 'employer'},
    )
    response_coverage = models.CharField(
        _('Application response coverage'),
        max_length=16,
        choices=RESPONSE_COVERAGE,
    )
    response_time = models.CharField(
        _('Usual first reply timeframe'),
        max_length=24,
        choices=RESPONSE_TIME,
    )
    revision = models.PositiveIntegerField(default=1, editable=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if self.user_id and self.user.kind != 'employer':
            from django.core.exceptions import ValidationError

            raise ValidationError({'user': _('An employer account is required.')})

    class Meta:
        verbose_name = _('Employer profile')
        verbose_name_plural = _('Employer profiles')
        constraints = [
            models.CheckConstraint(
                condition=models.Q(response_coverage__in=['all', 'selected', 'varies']),
                name='employers_employerprofile_response_coverage_valid',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    response_time__in=[
                        'under_week',
                        'one_two_weeks',
                        'two_weeks_month',
                        'over_month',
                        'variable',
                    ]
                ),
                name='employers_employerprofile_response_time_valid',
            ),
            models.CheckConstraint(
                condition=models.Q(revision__gte=1),
                name='employers_employerprofile_revision_positive',
            ),
        ]
