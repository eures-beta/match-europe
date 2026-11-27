# migrations

Historique versionné du schéma ; les migrations déplacent les tables en conservant les données.

[Dossier parent](../)

- [0001_initial.py](0001_initial.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0002_rename_match_evaluation.py](0002_rename_match_evaluation.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0003_rename_match_decision.py](0003_rename_match_decision.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0004_merge_offer_requirements.py](0004_merge_offer_requirements.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0005_offer_confirmations.py](0005_offer_confirmations.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0006_candidate_offer_model_names.py](0006_candidate_offer_model_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0007_candidate_offer_review_answer_dialogue.py](0007_candidate_offer_review_answer_dialogue.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0008_sharedconversation_sharedmessage.py](0008_sharedconversation_sharedmessage.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0009_candidate_offer_conversation_names.py](0009_candidate_offer_conversation_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0010_harmonize_model_names.py](0010_harmonize_model_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0011_harmonize_database_objects.py](0011_harmonize_database_objects.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0012_advisersearchfollowup.py](0012_advisersearchfollowup.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0013_search_followup_database_names.py](0013_search_followup_database_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0014_explicit_search_followup_fields.py](0014_explicit_search_followup_fields.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0015_job_offer_and_candidate_support.py](0015_job_offer_and_candidate_support.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0016_support_database_names.py](0016_support_database_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0017_offer_review_email.py](0017_offer_review_email.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0018_candidateofferreview_assigned_to_and_more.py](0018_candidateofferreview_assigned_to_and_more.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0019_review_database_names.py](0019_review_database_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0020_candidate_offer_review_event.py](0020_candidate_offer_review_event.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0021_move_profile_review_suggestion.py](0021_move_profile_review_suggestion.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0022_explicit_author_roles.py](0022_explicit_author_roles.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0023_explicit_user_relations.py](0023_explicit_user_relations.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0024_employer_offer_consent.py](0024_employer_offer_consent.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0025_employer_consent_database_names.py](0025_employer_consent_database_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0026_introductionfollowup_introductionfollowupevent.py](0026_introductionfollowup_introductionfollowupevent.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0026_rename_employer_candidate_review.py](0026_rename_employer_candidate_review.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0027_employer_review_requested_by_adviser.py](0027_employer_review_requested_by_adviser.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0027_followup_database_names.py](0027_followup_database_names.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0028_followup_matching.py](0028_followup_matching.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0029_matchconclusion_matchconclusionevent_and_more.py](0029_matchconclusion_matchconclusionevent_and_more.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0030_conclusion_guards.py](0030_conclusion_guards.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0031_alter_introductionfollowup_review.py](0031_alter_introductionfollowup_review.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0032_rename_match_followup.py](0032_rename_match_followup.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0033_remove_match_followup_review.py](0033_remove_match_followup_review.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0034_merge_employer_review_and_followup.py](0034_merge_employer_review_and_followup.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [0035_candidateofferreview_dialogue_progress.py](0035_candidateofferreview_dialogue_progress.py) — Ajoute la progression du dialogue au modèle historique avant son déplacement.
- [0035_extract_introductions_and_followup.py](0035_extract_introductions_and_followup.py) — Déplace les modèles de mise en relation et de suivi en conservant la progression du dialogue.
- [0036_complete_domain_extraction.py](0036_complete_domain_extraction.py) — Migration historique à conserver pour les mises à jour et retours arrière.
- [__init__.py](__init__.py) — Déclare le paquet Python.
- [_domain_transfer.py](_domain_transfer.py) — Fige le transfert des ContentTypes et le renommage des objets PostgreSQL.

- [0037_unify_match_events.py](0037_unify_match_events.py) — Copie réversible des trois journaux vers MatchEvent et contrôle des auteurs.
- [0038_complete_event_fusion.py](0038_complete_event_fusion.py) — Termine la suppression des trois tables sources.
