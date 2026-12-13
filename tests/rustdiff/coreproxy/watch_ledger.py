"""Seat watchproxy's record beside ledger.py (plans/v0627-rust/WATCHPROXY.md): the test ids that pass on the reference
lane and not on the Rust lane through this seat's forwards (DIFFERS, each with its reason: "limit" of the proxy or
"differ" in the Rust core), and the mutation kills (KILLS, each forwarded method with up to two test ids its fault
killed: `ledger.py --faults`, CAR_COREPROXY_FAULT=l10n.<function>). ledger.py merges DIFFERS into its own;
tests/test_core_ledger_watch.py holds both against the tree.

Not killed, and why: `l10n._windows_preferred` (this PC's languages: every test that reaches it patches it or sets the
override, so no test's outcome reads its answer) and `l10n.current` (composed in words.py as `resolve(_preference)`: no
case of its own; `resolve`'s kill is its).
"""
from __future__ import annotations

_OWN_CATALOGS = ("a test's own catalogs: it points l10n.DIRECTORY at files it wrote, which car-words (built with the "
                 "product's catalogs) never reads; words.py refuses the call (Refused) rather than read the test's files "
                 "in Python - a limit of the proxy, not a difference of car-words (diffs_leaves_words.py holds the "
                 "catalogs against the tag)")

DIFFERS: dict = {
    'test_l10n.LoaderTests.test_a_broken_translation_falls_back_to_english_instead_of_failing': ('limit', _OWN_CATALOGS),
    'test_l10n.LoaderTests.test_a_missing_key_is_english_and_a_present_one_is_translated': ('limit', _OWN_CATALOGS),
    'test_l10n.LoaderTests.test_an_unknown_locale_is_english': ('limit', _OWN_CATALOGS),
    'test_l10n.LoaderTests.test_formatting_never_raises_on_a_stray_brace': ('limit', _OWN_CATALOGS),
}

KILLS: dict = {
    'l10n.available': ['test_l10n.ShippedCatalogTests.test_every_supported_language_ships_a_catalog'],
    'l10n.catalog': ['test_mcp_sidepanel.BesideButtonTests.test_an_answer_that_keeps_the_page_here_or_a_refusal_hides_it_for_good_and_says_so', 'test_mcp_sidepanel.BesideButtonTests.test_every_language_has_its_words'],
    'l10n.embedded': ['test_right_to_left.CardMirrorTests.test_its_last_line_keeps_the_exact_id_one_run', 'test_right_to_left.DirectionTests.test_a_value_is_embedded_in_a_right_to_left_sentence_and_left_alone_in_any_other'],
    'l10n.fill': ['test_l10n.LoaderTests.test_a_catalog_anywhere_is_read_and_filled_by_the_same_rules'],
    'l10n.first_strong': ['test_right_to_left.DirectionTests.test_a_value_is_embedded_in_a_right_to_left_sentence_and_left_alone_in_any_other', 'test_right_to_left.DirectionTests.test_a_value_s_direction_is_its_first_strong_character'],
    'l10n.from_system': ['test_continuation.SettingsResolutionTests.test_follow_uses_the_interface_language_and_a_choice_does_not'],
    'l10n.messages': ['test_locale.CatalogTests.test_the_languages_match_the_message_catalog', 'test_locale.ReachTests.test_one_language_reaches_all_four'],
    'l10n.normalize': ['test_l10n.NormalizationTests.test_a_language_this_product_does_not_have_is_none_not_english', 'test_l10n.NormalizationTests.test_real_tags_reach_their_catalog'],
    'l10n.offered_endonyms': ['test_l10n.ShippedCatalogTests.test_twenty_two_catalogs_all_offered'],
    'l10n.placeholders': ['test_edition_label.ShownTests.test_every_catalog_says_each_in_a_word_of_its_own'],
    'l10n.preferred_languages': ['test_locale.DecisionTests.test_a_shipped_language_is_answered_in_that_language', 'test_locale.DecisionTests.test_korean_when_korean_is_the_primary_preference'],
    'l10n.resolve': ['test_continuation.SettingsResolutionTests.test_follow_uses_the_interface_language_and_a_choice_does_not'],
    'l10n.right_to_left': ['test_right_to_left.CardMirrorTests.test_its_last_line_keeps_the_exact_id_one_run', 'test_right_to_left.DirectionTests.test_a_value_is_embedded_in_a_right_to_left_sentence_and_left_alone_in_any_other'],
    'l10n.text': ['test_continuation.NewLanguagesTests.test_the_standard_text_of_v0610s_nine_languages_is_byte_for_byte_v0610s', 'test_continuation.WatcherSendsTheConfiguredMessageTests.test_a_change_made_while_it_waits_applies_to_that_recovery'],
}
