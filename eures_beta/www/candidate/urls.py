from django.urls import path
from eures_beta.www.matching import offer_reviews, dialogue
from eures_beta.www.candidate import (
    landing,
    journey,
    app,
    registration as registration_views,
)

urlpatterns = [
    path(
        'candidate/offer-reviews/<int:pk>/follow-up/',
        offer_reviews.workflow_reply,
        name='candidate_review_reply',
    ),
    path('candidate/offer-reviews/', offer_reviews.inbox, name='candidate_offer_inbox'),
    path(
        'candidate/offer-reviews/<int:pk>/',
        offer_reviews.dialogue,
        name='candidate_offer_confirmation',
    ),
    path(
        'candidate/offer-reviews/<int:pk>/dialogue/',
        dialogue.conversation,
        name='candidate_offer_dialogue',
    ),
    path(
        'candidate/profile/compare/',
        registration_views.compare,
        name='candidate_profile_compare',
    ),
    path(
        'candidate/registration/requested/',
        registration_views.requested,
        name='candidate_registration_requested',
    ),
    path(
        'candidate/registration/confirm/',
        registration_views.confirm,
        name='candidate_registration_confirm',
    ),
    path('candidate/profile/', registration_views.profile, name='candidate_profile'),
    path(
        'candidate/profile/edit/',
        registration_views.edit,
        name='candidate_profile_edit',
    ),
    path('candidate/agency/', landing.legacy_agency, name='candidate_agency'),
    path('candidate/app/', app.setup, name='candidate_app_setup'),
    path(
        'candidate/app/open/',
        app.setup,
        {'from_launcher': True},
        name='candidate_app_open',
    ),
    path(
        'candidate/app/manifest.webmanifest',
        app.manifest,
        name='candidate_app_manifest',
    ),
    path('candidate/app/sw.js', app.worker, name='candidate_app_worker'),
    path(
        'candidate/app/subscription/',
        app.subscription,
        name='candidate_app_subscription',
    ),
    path('candidate/prepare/', journey.journey, name='candidate_prepare'),
    path('candidate/', landing.landing, name='candidate_landing'),
]
