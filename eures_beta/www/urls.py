"""Application routes, independent of technical Django endpoints."""

from django.urls import include, path
from eures_beta.www.public import errors, views
from eures_beta.www.skills.views import suggestions as skill_suggestions

urlpatterns = [
    path("404.html", errors.example_not_found, name="example_not_found"),
    path("500.html", errors.example_server_error, name="example_server_error"),
    path('matching/', include('eures_beta.www.matching.urls')),
    path(
        'api/occupation-skills/', skill_suggestions, name='occupation_skill_suggestions'
    ),
    path('', include('eures_beta.www.accounts.urls')),
    path('', include('eures_beta.www.invitations.urls')),
    path("", include("eures_beta.www.employer.urls")),
    path("", include("eures_beta.www.candidate.urls")),
    path('privacy/', views.privacy, name='privacy'),
    path("", views.home, name="home"),
    path("statistics/", views.statistics, name="statistics"),
    path("project/", views.project, name="project"),
    path("journal/", views.journal, name="journal"),
    path("design-system/", views.design_system, name="design_system"),
    path('', include('eures_beta.www.public.legacy_urls')),
]
