# InScribe production monitor and ticker (issue #359): comparison with the original build

Original views (desktop 1280x800, phone 390x844): the original build's
reference renders were not available for this comparison. The original-side
column comes from the measurements file
`2026-12-07-inscribe-production-monitor-gaps-measurements.md`; the new-side
column from this branch's own renders.
New states: `python3 -m surfaces.inscribe_production.design_gate --all ... --viewport laptop|mobile`
on 96c2891c. The original rig had one group; the new states have two (group-b one phase ahead).

## Per state

| original view | new state | verdict |
|---|---|---|
| `1__dashboard` desktop | `dashboard-terms` laptop | same: two full-width cards side by side, "As of" with date and time, Terms and Questions blocks |
| `1__dashboard` phone | `dashboard-terms` mobile | same: cards stacked at full width |
| `2__dashboard` desktop | `dashboard-questions` laptop | same |
| `2__dashboard` phone | `dashboard-questions` mobile | same |
| `3__dashboard` desktop | `dashboard-interviews` laptop | same: "Interview N" with short forms, terms, questions; group-b carries the "Interview mode" badge |
| `3__dashboard` phone | `dashboard-interviews` mobile | same: lines wrap inside the card, no overflow |
| `4__dashboard` desktop | `dashboard-frame` laptop | same, minus the story, core theme and main conflict lines (Q3) |
| `4__dashboard` phone | `dashboard-frame` mobile | same, minus the story, core theme and main conflict lines (Q3) |
| `5__dashboard` desktop | `dashboard-selection` laptop | same, minus the theme-as-title (Q3) |
| `5__dashboard` phone | `dashboard-selection` mobile | same, minus the theme-as-title (Q3) |
| `6__dashboard` desktop | `dashboard-cards` laptop | same |
| `6__dashboard` phone | `dashboard-cards` mobile | same |
| `7__dashboard` desktop | `dashboard-script` laptop | same: "Act 7/7", all seven segments filled |
| `7__dashboard` phone | `dashboard-script` mobile | same |
| `4__dashboard_ticker` desktop | `dashboard-ticker` laptop | same: "Last update" and "Next ~HH:MM" line, tech light, newest entry open, older ones collapsed with time, age and group; both groups interleaved newest first |
| `4__dashboard_ticker` phone | `dashboard-ticker` mobile | same |

Not compared: the original's `pre` and `post` states and its projector size
(1920x1080) — `states.toml` declares neither.

## Per element

Every row reads "same" or names its question from the plan addendum.

| element | original | new | verdict |
|---|---|---|---|
| card layout | cards span the full width | `auto-fit`, cards span the width | same |
| act text and bar | "Act n/7 · name", 7 segments | same | same |
| interviews | "Interview N" + short forms | same | same |
| terms, questions | from their phases | same | same |
| setting, characters | from phase 4/5 | same | same |
| story, core theme, main conflict, theme as title | from phase 4/5 | left out (no field holds them) | Q3 |
| own/AI marks, "previous list" | shown on lists | left out (no data source) | Q4 |
| scene list | none on the monitor | none | same |
| Log | one closed per card | one closed per card | same |
| Log content | recordings, condensations, scene count, last activity, incidents, calls table | same layout; recordings derived, Median "—", extra lists dropped | Q6 |
| Bot assignment | one closed per page, with its columns | same; chat_id column shows "—" | Q7 |
| "As of" | date and time | date and time | same |
| page titles | the original build's titles name its product | "CoThinker — Dashboard" / "CoThinker — Ticker" | deliberate difference: the title names this product (Q1) |
| title link to the group page | link with the group's token | `group_base` option, default `/g/<token>` | Q2 |
| "Interview mode" badge | while recording | while recording | same |
| attention hint | several triggers | only the failed-calls trigger | Q5 |
| reopening a collapsed element | by its summary text | by its summary text | Q11 |
| ticker "Last update", "Next ~HH:MM" | newest + 10-minute interval | same, fixed 10 minutes | Q8 |
| ticker stuck warning | after 15 minutes | same, fixed 15 minutes | Q8 |
| ticker entry head and group tag | time + age, group tags | same | same |
| ticker entries | one entry per ticker line, never merged by time | one entry per note (notes are per group, so entries are smaller and more numerous) | same (Q9) |
| newest open, older collapsed | yes | yes | same |
| ticker tech light | traffic light, closed; label in the entry text size | same, label has the same font size as the entry text | same |
| ticker refresh | full reload of the page every 60 s | full reload of the page every 60 s | same (Q10) |
| translation of card text | read from a translation cache | the page request reads the operator-text cache only (no model call per request); a background filler started with the dashboard app fills the cache; text not yet cached stays in its original language | same in result, deliberate difference in mechanism (Q12) |
| original-side renders | private | not reachable from the public repository | Q13 |
| note writer | an external periodic tool | the fixture only; no production writer on main | same (outside this surface) |

## The original build's tests for the monitor and ticker

Source: the original build's `tests/` directory (a frozen repository, read from
the operator's workstation; the original test names are German and are quoted
as they are, with the instance-specific profile word written as `<profile>`).
Names of new tests are in `surfaces/inscribe_production/tests/` unless a path is
given. Verdicts: **ported** (new test named), **n/a** (not applicable, with
reason), **open** (no counterpart found; the maintainer decides whether to port
it or accept the gap). The mapping is by test name and subject. The original
tests were not run against the new build, and the reasons given for "n/a" are
read from the original test names, not from its source.

### test_web_ticker.py (ticker)

| original test | verdict |
| --- | --- |
| test_falscher_token_404 | ported: `test_dashboard_requires_operator_token` (tests/test_inscribe_production_dashboard.py) |
| test_ohne_umgebungsvariable_200_und_freundlicher_text | n/a: the original reads a ticker file named by an environment variable; the new ticker reads notes from the group runtime, so there is no unset-variable case |
| test_datei_fehlt_200_und_freundlicher_text | ported: `test_ticker_empty` (tests/test_inscribe_production_dashboard.py) |
| test_eintraege_neueste_zuerst | ported: `test_entries_are_ordered_by_their_time_not_by_group` |
| test_unvollstaendige_zeile_wird_ignoriert | ported (nearest case): `test_a_malformed_note_time_is_treated_as_untimed` |
| test_altes_format_rendert_weiterhin | n/a: the old file line format does not exist in the new notes store |
| test_tab_im_dashboard_nur_mit_gesetzter_umgebungsvariable | n/a: the ticker link is always in the monitor heading (`test_as_of_and_ticker_link_sit_in_the_heading`); there is no environment switch |
| test_technik_steckt_in_geschlossenem_details_ohne_open_attribut | ported: `test_tech_lines_fold_into_a_traffic_light` |
| test_technik_ampel_gruen_ohne_warnung | ported: `test_empty_tech_is_all_clear` |
| test_technik_ampel_gelb_mit_anzahl_der_warnungen | ported: `test_tech_lines_fold_into_a_traffic_light` |
| test_inhalt_block_steht_vor_dem_technik_block | ported: `test_note_lines_become_a_list_under_the_group`, `test_no_tech_block_without_tech` |
| test_inhalt_gruppiert_nach_g1_g2_g3_praefix | ported: `test_each_head_carries_its_own_group` (the new notes carry the group as a field, not as a line prefix) |
| test_echte_ul_bullets_statt_rohem_punkt_text | ported: `test_note_lines_become_a_list_under_the_group` |
| test_stale_warnung_wenn_neuester_eintrag_ueber_15_minuten_alt | ported: `test_the_status_warns_when_the_ticker_is_stuck`, `test_fifteen_minutes_is_not_stuck` |
| test_keine_stale_warnung_bei_frischem_eintrag | ported: `test_a_note_written_this_minute_is_just_now` |
| test_aeltere_eintraege_sind_eingeklappte_details | ported: `test_only_the_newest_entry_is_open` |

### test_ticker_status_lauf.py (ticker)

| original test | verdict |
| --- | --- |
| test_alter_eintrag_aber_frischer_lauf_ist_nicht_stuck | n/a: the original takes a run date into account; the new status uses the newest note time only (question for the maintainer: should a run date count?) |
| test_kein_lauf_seit_langem_ist_stuck | ported: `test_the_status_warns_when_the_ticker_is_stuck` |
| test_ohne_laufdatum_wie_bisher | ported: `test_an_untimed_newest_still_has_a_status_line` |

### test_web_dashboard_token.py (monitor)

| original test | verdict |
| --- | --- |
| test_ohne_token_bleibt_die_uebersicht_unter_root | n/a: the new monitor answers 404 at the root by design (`test_root_answers_404`) |
| test_mit_token_ist_root_404_und_u_token_zeigt_die_uebersicht | ported: `test_root_answers_404`, `test_dashboard_requires_operator_token` |
| test_startseite_unter_root_wenn_gesetzt | n/a: same reason as the first row |

### test_web_dashboard_en.py (monitor, language profiles)

| original test | verdict |
| --- | --- |
| test_deutsch_byte_gleich_wie_vorher, test_deutsch_leer_byte_gleich_wie_vorher, test_deutsch_ohne_details, test_deutsch_unbekanntes_bleibt_roh | ported in part: `test_german_words_are_the_original_ones`, `test_german_as_of_keeps_the_original_separator`; the byte-for-byte comparison with an earlier render is n/a (that render is not in this repository) |
| test_\<profile\>_ohne_deutsche_woerter, test_\<profile\>_ohne_deutsche_signale, test_positivkontrolle_deutsch_schlaegt_an | open: no test scans the English page for German words |
| test_\<profile\>_lang_und_datum, test_\<profile\>_dezimalpunkt | ported: `test_as_of_carries_date_and_time`, `test_the_bot_table_carries_the_date` |
| test_\<profile\>_beschriftet_und_unbekanntes_bleibt_roh | ported: `test_bot_table_has_the_original_columns` |
| test_\<profile\>_technikteil_eingeklappt | ported: `test_log_has_no_phase_change_or_tool_call_list`, `test_log_numbers_follow_the_original` |
| test_\<profile\>_leer_ohne_karte | ported: `test_no_groups_uses_the_original_sentence_and_keeps_the_bot_table` |
| test_einklappen_nur_im_profil_gesetzt | n/a: the new monitor has no per-profile switches |

### test_web_dashboard_fragen.py (monitor, question list)

| original test | verdict |
| --- | --- |
| the seven test_geschlossen_* tests and test_html_geschlossene_liste_zeigt_alle_sieben_geclustert | open: the clustering by term, numbering and origin marks of a closed list have no test; only `test_a_closed_list_has_no_progress_line_and_no_empty_heading` touches the closed list |
| the three test_offen_* tests with a "ja" row, test_html_offen_ohne_ja_zeigt_bisherige_liste_mit_hinweis | ported in part: `test_while_sorting_only_kept_rows_by_term_and_the_progress_line` |
| test_offen_ohne_eine_einzige_ja_zeile_ist_leer_aber_kein_none, test_ohne_jede_frage_ist_none, test_html_ohne_fragen_bleibt_feld_weg | ported: `test_sorting_with_nothing_kept_shows_no_questions`, `test_no_piece_no_sections` |
| test_html_offene_sortierung_zeigt_fortschrittszeile | ported: `test_while_sorting_only_kept_rows_by_term_and_the_progress_line` |
| test_html_eigen_und_ki_markierung_steht_an_der_frage | open: no test for the own/AI mark on a question |
| test_html_volle_liste_traegt_keine_zeilenkappung | open |
| the test for another instance's old question list | n/a: it pins a profile of another instance |

### test_web_dashboard_gestalt.py (monitor, look and attention hint)

| original test | verdict |
| --- | --- |
| test_gestaltet_nur_im_profil_gesetzt, test_deutsch_ohne_gestaltung | n/a: the new monitor has one look from the design tokens, no profile switch |
| test_\<profile\>_traegt_die_tokens_des_entwurfs, test_das_dashboard_css_haelt_die_regeln_der_gestaltung | ported: `test_monitor_page_has_no_colour_literal_and_inlines_the_tokens`, `test_fonts_named_by_the_inlined_tokens_resolve` (tests/test_inscribe_production_dashboard.py), `test_monitor_layout_chromium.py` |
| test_jede_karte_zeigt_ihre_phase_als_fortschritt, test_der_fortschritt_steht_nicht_im_log | ported: `test_monitor_shows_each_group_per_phase` (test_monitor_acceptance.py), `test_log_has_no_phase_change_or_tool_call_list` |
| test_leere_felder_stehen_nicht_da, test_der_inhalt_steht_ohne_doppelte_phase_und_ohne_leitfaden, test_der_botname_steht_nur_noch_in_der_zuordnung, test_der_figurenblock_nennt_nur_namen | ported in part: `test_no_piece_no_sections`, `test_setting_and_characters_come_before_the_interviews` |
| test_lange_felder_werden_gekappt | open: no test of field truncation |
| test_ein_problem_steht_als_hinweis_ausserhalb_des_logs, test_ohne_problem_kein_hinweis, test_fehlschlaege_im_fenster | ported: `test_attention_hint_names_failed_calls`, `test_attention_hint_sits_between_bar_and_content`, `test_only_failures_of_the_last_two_hours_count` |
| test_kostendeckel_nah_ist_ein_problem, test_kosten_unter_der_schwelle_sind_kein_problem, test_kosten_heute_und_deckel | open: the new hint covers failed calls only; there is no cost-cap hint |
| test_ein_stiller_bot_ist_ein_problem, test_der_hinweis_nennt_die_letzte_problemart, test_routinevorfaelle_loesen_keinen_hinweis_aus, test_die_problemliste_nennt_nur_arten_die_der_code_schreibt | open: no silent-bot hint, no problem-kind list |
| test_ein_fehlschlag_von_heute_frueh_loest_keinen_hinweis_aus | ported: the 2-hour window in `test_only_failures_of_the_last_two_hours_count` |
| test_unbeantwortet_zaehlt_alte_ungelesene_eingaenge, test_gelesenes_ist_nicht_unbeantwortet, test_unbeantwortet_ohne_web_post_tabelle_ist_none | n/a: the unanswered-input count reads a web-post table the new runtime does not have |
| test_keine_rohdaten_ueber_die_grenzen | ported in part: `test_token_is_escaped_in_the_href`, `test_translated_text_is_escaped`, `test_malformed_question_data_does_not_break_the_page` |

### test_web_dashboard_uebersetzung.py (monitor, translation)

| original test | verdict |
| --- | --- |
| test_uebersetzen_nur_im_profil_gesetzt | ported in part: `test_the_fill_skips_a_group_already_in_the_operator_language`, `test_a_miss_in_the_operator_language_is_not_marked_pending` |
| test_zeigt_hauptthema_als_ueberschrift_und_titel_als_unterzeile, test_zeigt_englische_felder_aus_dem_cache, test_zeigt_englische_fragen_aus_dem_cache, test_zeigt_englische_ueberschriften_aus_dem_cache, test_zeigt_englische_vorher_liste_aus_dem_cache | ported: `test_card_terms_follow_the_operator_language_from_the_cache`, `test_every_free_text_goes_through_the_lookup_but_labels_stay`, `test_translated_operator_text_from_cache` (tests/test_inscribe_production_dashboard.py) |
| test_frage_text_hasht_die_rohe_zeile_nicht_den_gestutzten_text, test_ohne_q_schluessel_bleibt_fragetext_dezent_markiert | n/a: the new cache is keyed by the text itself, not by a question key |
| test_ohne_cache_zeigt_original_dezent_markiert | ported: `test_a_cache_miss_keeps_the_original_text_marked_pending_and_calls_no_model` |
| test_veralteter_cache_gilt_als_ausstehend | open: the new cache has no staleness check |
| test_ohne_schalter_kein_marker_auch_mit_cache_in_den_daten, test_dashboard_inhalt_html_ohne_cache_ist_byte_gleich_zur_vorherigen_form | n/a: no switch, and no earlier byte form to compare |

### test_dashboard_interviews_voll.py (monitor)

| original test | verdict |
| --- | --- |
| test_interviewliste_nicht_in_gekapptem_dd, test_css_kappt_interviewliste_nicht | ported in part: `test_interview_line_shows_every_short_form` (HTML side only; no CSS-truncation test) |

Open items for the maintainer: German-word scan of the English page, closed-list
numbering and origin marks, own/AI mark, full list without line truncation,
field truncation, cost-cap and silent-bot hints, stale cache.
