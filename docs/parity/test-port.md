# Test-port list

Generated from `docs/parity/test-port.toml`; do not edit by hand.

| module | verdict | where |
|---|---|---|
| `cue_table` | not-applicable | tests original-only content |
| `design_gate_hub_url` | not-applicable | tests original-only content |
| `design_gate_phone_capture` | not-applicable | tests original-only content |
| `design_gate_phone_checks` | not-applicable | tests original-only content |
| `design_gate_wall_coords` | not-applicable | tests original-only content |
| `discussion_eval_phone_ui` | deferred | #402: browser behaviour check without a declared state yet |
| `feedback_e2e` | ported | tests/test_feedback_round.py::test_feedback_recording_matches_golden |
| `feedback_points` | ported | tests/test_condense_one_day.py::test_feedback_points_match_golden |
| `floor_demo_build` | not-applicable | tests a deployment script / systemd unit |
| `gp_desk_discussion_w_line` | deferred | #402: port has no test for this pure function yet |
| `gp_desk_mic_gate` | ported | state:M-phone-seat-taken-released, state:M-odesk-tile-amber, state:M-odesk-tile-red, state:M-odesk-mic-gate-dash, state:M-odesk-mic-gate-ok, state:M-odesk-mic-gate-blocked, state:M-odesk-mic-gate-override, state:M-odesk-force-start, state:M-odesk-ring-mic-missing, state:M-odesk-ring-all-mic-ok, state:M-odesk-alert-mic-missing-amber, state:M-odesk-alert-mic-speaking-red |
| `gp_desk_retry_poster` | ported | state:M-odesk-prologue-writing, state:M-odesk-prologue-done, state:M-odesk-prologue-poster, state:M-odesk-retry-poster |
| `gp_desk_room_look_transition` | deferred | #402: room-look control path has no port test yet |
| `gp_desk_room_wide_strips` | ported | state:M-odesk-tile-idle, state:M-odesk-tile-ok, state:M-odesk-room-chip-idle, state:M-odesk-room-chip-held, state:M-odesk-room-chip-live |
| `gp_desk_transcript_history` | ported | state:M-tdesk-stt-live |
| `hub_board_start_seat` | ported | state:M-phone-panel-board |
| `hub_config` | not-applicable | module absent at the original commit |
| `hub_discussion_not_seat_turn` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_discussion_seats_panel` | ported | state:M-phone-panel-setting-check |
| `hub_feedback_keywords_reset` | not-applicable | module absent at the original commit |
| `hub_interview_clock_from_intro` | ported | plugins/interview_round/tests/test_interview_round_seats.py::test_interview_clock_starts_from_intro_end |
| `hub_interview_connected_ring` | ported | state:M-odesk-alert-seats-missing-amber |
| `hub_login_gate` | ported | state:M-phone-login-mic-allowed, state:M-phone-login-mic-blocked, state:M-phone-login-mic-busy, state:M-odesk-mic-gate-ok, state:M-odesk-mic-gate-blocked |
| `hub_mic_restart_graceful_shutdown` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_mic_restart_restore` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_ops_metrics` | ported | state:M-odesk-alert-turn-stuck, state:M-odesk-alert-turn-no-ack, state:M-odesk-alert-reconnects |
| `hub_own_question_pick` | ported | state:M-phone-turn-answering |
| `hub_pass_turn` | ported | state:M-phone-turn-pass-on, state:M-odesk-pass-due |
| `hub_phone_poster` | ported | plugins/poster/tests/test_poster.py::test_poster_route_serves_artefact |
| `hub_prologue_seats_show_prologue` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_q3_turn_done_flush` | ported | plugins/interview_round/tests/test_interview_round_seats.py::test_turn_done_flush |
| `hub_restart_bound_roles` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_seat_after_skip_roles` | ported | state:M-odesk-vorstellen-skip |
| `hub_seat_enrolled_label_detect` | ported | state:M-phone-turn-detected |
| `hub_seat_hello_start_lock_log` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_seat_label_filter` | ported | state:M-phone-turn-not-recognised, state:M-odesk-alert-not-recognised |
| `hub_seat_person_view_state` | ported | state:M-phone-mic-granted |
| `hub_seat_role_binding_stable` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_seat_wins` | ported | state:M-phone-panel-seat-taken, state:M-phone-mic-refused, state:M-phone-seat-taken-busy, state:M-odesk-alert-seat-conflict |
| `hub_seats_file` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_setting_check_replay` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_short_link` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_speak_queue_unified` | ported | tests/test_speak_queue.py::test_first_request_becomes_speaker_immediately, tests/test_speak_queue.py::test_second_request_queued_behind_nobody, tests/test_speak_queue.py::test_takeover_by_head_ends_current_speakers_contribution |
| `hub_stale_label_binding` | not-applicable | tests an internal mechanism with no visible state |
| `hub_start_seat_mic` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_strings_js_route` | not-applicable | tests an internal mechanism with no visible state |
| `hub_talk_share_waits_voiceprint` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `hub_turn_auto_start` | ported | state:M-phone-turn-ready |
| `login_gate` | ported | state:M-phone-login-mic-allowed, state:M-phone-login-mic-blocked, state:M-phone-login-mic-busy, state:M-phone-login-mic-pending, state:M-phone-login-mic-hidden |
| `mic_badge_reported_only` | ported | state:M-floor-mic-badge, state:M-odesk-ring-mic-missing |
| `own_role_stays` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `phone_fit` | deferred | #402: port has no test for this pure function yet |
| `phone_frame_standard` | ported | state:M-phone-panel-board, state:M-phone-panel-interview-mic |
| `role_enroll` | ported | state:M-phone-panel-role-finding |
| `room_config` | deferred | #402: port has no test for this pure function yet |
| `room_grid` | ported | state:M-floor-grid-faded, state:M-floor-testgrid |
| `room_talk_time` | ported | tests/test_room_talk_time.py::test_average_over_all_40_present_not_over_the_2_who_spoke |
| `start_seats_spread` | ported | plugins/interview_round/tests/test_interview_round_seats.py::test_turn_order_matches_golden, plugins/interview_round/tests/test_interview_round_seats.py::test_connected_ring_matches_golden |
| `table_frame_band` | deferred | #402: browser layout check without a declared state yet |
| `table_login_mic` | ported | state:M-phone-panel-board, state:M-phone-login-mic-allowed, state:M-phone-login-mic-blocked, state:M-phone-login-mic-busy, state:M-phone-login-mic-pending, state:M-phone-login-mic-hidden |
| `table_own_turn_live` | deferred | #402: port has no test for this pure function yet |
| `table_pulse_cue_gating` | deferred | #402: port has no test for this pure function yet |
| `table_q5_order` | deferred | #402: browser layout check without a declared state yet |
| `table_speak_queue_sticky` | ported | state:M-phone-mic-button-speak |
| `table_state_login_gate` | ported | state:M-phone-login-mic-allowed, state:M-phone-login-mic-blocked, state:M-phone-login-mic-busy, state:M-phone-login-mic-pending, state:M-phone-login-mic-hidden |
| `table_your_turn_start_lock` | ported | state:M-phone-control-locked, state:M-phone-control-unlocked |
| `wall_demo_build` | not-applicable | tests a deployment script / systemd unit |
| `wall_demo_tables` | not-applicable | tests a deployment script / systemd unit |
| `wall_feedback_layout` | ported | state:M-wall-feedback |
| `wall_geometry` | not-applicable | tests original-only content |
| `wall_hint_feedback_wording` | ported | state:M-wall-hint-feedback |
| `wall_hint_fit` | ported | surfaces/external_display/tests/test_external_display_hint_fit.py::test_hint_element_is_scaled_to_fit_and_stays_on_one_line |
| `wall_hint_look` | deferred | #402: browser layout check without a declared state yet |
| `wall_hint_timer` | ported | state:M-wall-hint-arrive, state:M-wall-hint-introduce, state:M-wall-hint-role-finding, state:M-wall-hint-interview, state:M-wall-hint-sort |
| `wall_hub_identity` | ported | state:M-wall-terms |
| `wall_legend` | ported | state:M-wall-legend |
| `wall_person_symbol_measure_browser` | deferred | #402: browser layout check without a declared state yet |
| `wall_q0b_seat_ring_browser` | deferred | #402: browser layout check without a declared state yet |
| `wall_q8_cross_table_merge` | not-applicable | module absent at the original commit |
| `wall_q8_no_duplicates` | ported | state:M-wall-feedback |
| `wall_q8_open_page_sync` | not-applicable | module absent at the original commit |
| `wall_q8_poster_repel` | ported | state:M-wall-posters, state:M-wall-feedback |
| `wall_q8_transition` | ported | state:M-wall-transition-feedback |
| `wall_term_growth_367` | not-applicable | module absent at the original commit |
| `wall_theme_layout` | deferred | #402: port has no test for this pure function yet |
| `wall_themes` | ported | plugins/contrast_pairs/tests/test_contrast_pairs.py::test_wall_themes_matches_golden |
| `wall_themes_machine` | deferred | #402: port has no test for this pure function yet |
| `wall_themes_page` | deferred | #402: browser layout check without a declared state yet |
| `wall_themes_q8` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `wall_themes_step` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `wall_themes_strength` | not-applicable | tests the original's own test tooling |
| `wall_themes_style` | not-applicable | tests the original's own test tooling |
| `wall_wifi` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_app` | ported | state:M-results-list-empty |
| `workshop_block` | ported | state:M-phone-panel-mic, state:M-wall-hint-sort |
| `workshop_bullets` | ported | tests/test_capture_bullets_one_day.py::test_is_real_answer_or_boundary, tests/test_capture_bullets_one_day.py::test_pairing_matches_golden, tests/test_capture_bullets_one_day.py::test_final_notes_match_golden |
| `workshop_client_log` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_contrast` | ported | surfaces/design/tests/test_contrast.py::test_contrast_ratio_matches_known_wcag_examples, surfaces/design/tests/test_contrast.py::test_default_theme_ink_and_muted_on_surface_and_sheet_meet_4_5 |
| `workshop_cue_actuals_hub` | ported | tests/test_block_timer_phases.py::test_drift_and_projected_end_match_hub_golden_on_a_cue_sequence, plugins/timer/tests/test_timer.py::test_anchor_survives_restart_without_a_move, tests/test_inscribe_workshop_desk.py::test_reset_returns_to_first_cue |
| `workshop_cue_back_interview` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_cue_pointer_hub` | ported | state:M-odesk-go-due |
| `workshop_dark_mode` | ported | surfaces/design/tests/test_contrast.py::test_default_theme_is_dark_and_main_content_ink_meets_7_to_1 |
| `workshop_dark_mode_phones` | deferred | #402: browser layout check without a declared state yet |
| `workshop_desk` | ported | state:M-tdesk-layout-seats, state:M-tdesk-layout-views, state:M-tdesk-size-phone, state:M-tdesk-size-big, state:M-tdesk-solo |
| `workshop_desk_control` | ported | state:M-tdesk-phase-bar-hidden, state:M-tdesk-timer-over, state:M-tdesk-pending, state:M-tdesk-demo, state:M-odesk-not-live, state:M-odesk-next-due, state:M-odesk-offline |
| `workshop_discussion_eval_hub` | ported | tests/test_condense_one_day.py::test_discussion_eval_matches_golden, tests/test_condense_one_day.py::test_sweep_runs_on_schedule_from_ticks |
| `workshop_dossier` | ported | plugins/contrast_pairs/tests/test_contrast_pairs.py::test_dossier_matches_golden |
| `workshop_echo` | ported | tests/test_capture_bullets_one_day.py::test_echo_rolling_matches_golden |
| `workshop_effects_control` | deferred | #402: room-look control path has no port test yet |
| `workshop_fake_hub` | not-applicable | tests the original's own test tooling |
| `workshop_fallback` | ported | state:M-tdesk-stt-live, state:M-tdesk-stt-fallback, state:M-tdesk-stt-disabled |
| `workshop_feedback` | ported | state:M-phone-goodbye |
| `workshop_feedback_eval_hub` | ported | tests/test_condense_one_day.py::test_feedback_points_match_golden, tests/test_capture_terms_table.py::test_eval_terms_routed_to_board |
| `workshop_feedback_rec` | ported | state:M-feedback-idle, state:M-feedback-recording, state:M-feedback-uploading, state:M-feedback-saved, state:M-feedback-failed, state:M-feedback-denied, state:M-feedback-unsupported, state:M-feedback-404 |
| `workshop_floor_calibrate` | ported | state:M-floor-testgrid |
| `workshop_floor_feedback_circle` | ported | state:M-floor-feedback-circle |
| `workshop_floor_layout` | deferred | #402: port has no test for this pure function yet |
| `workshop_floor_markers` | ported | state:M-floor-seat-marker |
| `workshop_floor_markers_render` | ported | state:M-floor-mic-badge, state:M-floor-table-complete |
| `workshop_floor_page` | ported | state:M-floor-blackout |
| `workshop_floor_qrcode` | ported | state:M-floor-seat-qr, state:M-floor-no-seat-qr |
| `workshop_floor_room_look_live` | deferred | #402: room-look control path has no port test yet |
| `workshop_floor_spot` | deferred | #402: browser layout check without a declared state yet |
| `workshop_flow` | ported | plugins/interview_round/tests/test_interview_round_seats.py::test_question_deck_matches_golden |
| `workshop_frame_band` | deferred | #402: browser layout check without a declared state yet |
| `workshop_gain_cal_takeover` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_hot_reload` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_hub` | not-applicable | tests the original's own test tooling |
| `workshop_hub_attribution_mic` | ported | tests/test_stt_mic_holder.py::test_holder_at_exact_change_picks_new_holder, tests/test_stt_mic_holder.py::test_final_gets_the_holder_at_its_audio_start_not_now |
| `workshop_hub_echo_pairs` | not-applicable | module absent at the original commit |
| `workshop_hub_feedback_mode` | ported | state:M-phone-feedback-live, state:M-phone-feedback-audio |
| `workshop_hub_parts` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_hub_speaking_person` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_hub_views` | ported | state:M-phone-mic-granted, state:M-phone-mic-refused |
| `workshop_item_diff` | deferred | #402: port has no test for this pure function yet |
| `workshop_js` | deferred | #402: port has no test for this pure function yet |
| `workshop_js_object_literal` | deferred | #402: port has no test for this pure function yet |
| `workshop_label_filter_hub` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_language` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_language_guard` | ported | tests/test_language_guard.py::test_matches_language, tests/test_language_guard.py::test_detects_german |
| `workshop_latency` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_login_line` | deferred | #402: port has no test for this pure function yet |
| `workshop_login_line_gate_browser` | not-applicable | module absent at the original commit |
| `workshop_manual_phases` | ported | state:M-tdesk-phase-bar, state:M-tdesk-phase-bar-auto |
| `workshop_mic_button` | ported | state:M-phone-turn-listening, state:M-phone-mic-button-start, state:M-phone-mic-button-done, state:M-phone-mic-button-disabled, state:M-phone-mic-status-recording, state:M-phone-mic-status-paused, state:M-phone-mic-status-off, state:M-phone-mic-status-not-yet |
| `workshop_mic_off` | ported | state:M-phone-audio-off, state:M-phone-mic-off |
| `workshop_mic_resume` | ported | state:M-phone-mic-resume-suspended, state:M-phone-mic-resume-busy, state:M-phone-mic-resume-blocked |
| `workshop_motion` | deferred | #402: port has no test for this pure function yet |
| `workshop_no_stray_literals` | not-applicable | tests the original's own test tooling |
| `workshop_object_icons` | ported | tests/test_external_display_symbols.py::test_fixture_instance_serves_its_two_symbols |
| `workshop_ops_state` | ported | state:M-odesk-status-no-seats, state:M-odesk-status-interview, state:M-odesk-status-sort, state:M-odesk-status-prologue, state:M-odesk-status-feedback, state:M-odesk-status-vorstellen |
| `workshop_page` | ported | state:M-phone-mic-granted, state:M-phone-panel-interview-questions, state:M-phone-goodbye, state:M-phone-panel-prologue |
| `workshop_passive_view` | ported | state:M-phone-panel-combined |
| `workshop_phone_one_screen` | deferred | #402: browser layout check without a declared state yet |
| `workshop_phones` | ported | state:M-phone-mic-granted, state:M-phone-mic-refused, state:M-phone-panel-timer, state:M-phone-panel-now |
| `workshop_pinned_action` | deferred | #402: browser layout check without a declared state yet |
| `workshop_poster` | ported | state:M-results-poster-absent |
| `workshop_poster_agent` | ported | plugins/poster/tests/test_poster_accept.py::test_motif_with_lettering_word_is_rejected, plugins/poster/tests/test_poster_accept.py::test_agent_run_returns_the_string_field |
| `workshop_poster_motif` | ported | plugins/poster/tests/test_poster.py::test_motif_matches_golden, plugins/poster/tests/test_poster_accept.py::test_title_plain_is_accepted_and_quotes_are_stripped |
| `workshop_poster_strip` | ported | plugins/poster/tests/test_poster.py::test_strip_matches_golden |
| `workshop_probe_demo` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_prologue_check` | ported | tests/test_write_text_prologue.py::test_scene_matches_golden |
| `workshop_prologue_editor` | ported | tests/test_write_text_prologue.py::test_run_matches_golden |
| `workshop_prologue_fast` | ported | tests/test_write_text_prologue.py::test_fast_path_matches_golden |
| `workshop_prologue_genre` | not-applicable | tests a paid model prompt, not visible behaviour |
| `workshop_prologue_hint` | ported | state:M-phone-scene-late, state:M-phone-scene-failed |
| `workshop_prologue_input` | ported | tests/test_write_text_prologue.py::test_input_collection_matches_golden |
| `workshop_prologue_one_screen` | ported | state:M-phone-panel-prologue |
| `workshop_prologue_orchestrator` | ported | tests/test_write_text_prologue.py::test_orchestrator_matches_golden |
| `workshop_prologue_premise` | ported | tests/test_write_text_prologue.py::test_premise_matches_golden |
| `workshop_prologue_run` | ported | tests/test_write_text_prologue.py::test_run_matches_golden |
| `workshop_prologue_run_profiles` | ported | tests/test_write_text_prologue.py::test_run_matches_golden |
| `workshop_prologue_style` | not-applicable | tests a paid model prompt, not visible behaviour |
| `workshop_prologue_time` | ported | state:M-phone-panel-prologue-timer, state:M-odesk-alert-prologue-late |
| `workshop_q2q3_ui` | ported | state:M-phone-panel-board, state:M-phone-mic-button-speak |
| `workshop_q3_entry_roles` | ported | state:M-phone-panel-interview-mic, state:M-phone-panel-interview-questions, state:M-phone-turn-answering, state:M-phone-mic-button-done |
| `workshop_q5_wall_live` | ported | tests/test_capture_terms_table.py::test_terms_from_utterances_match_golden |
| `workshop_questions` | ported | state:M-phone-panel-interview-questions |
| `workshop_release` | ported | state:M-phone-scene-ready, state:M-results-index, state:M-results-table, state:M-results-table-404 |
| `workshop_results` | ported | state:M-results-landing, state:M-results-redirect, state:M-results-index-empty, state:M-results-graph, state:M-results-graph-empty, state:M-results-gone |
| `workshop_room_grid_seam` | deferred | #402: browser layout check without a declared state yet |
| `workshop_room_login_lines` | deferred | #402: browser layout check without a declared state yet |
| `workshop_room_look` | ported | tests/test_external_display.py::test_layout_from_instance_content_with_generic_default |
| `workshop_room_look_apply` | deferred | #402: port has no test for this pure function yet |
| `workshop_room_look_hub` | deferred | #402: room-look control path has no port test yet |
| `workshop_room_mode` | ported | state:M-wall-transition-welcome, state:M-wall-transition-envision |
| `workshop_room_mode_floor` | ported | state:M-floor-grid-faded |
| `workshop_room_mode_phone` | ported | state:M-phone-room-mode |
| `workshop_room_mode_wall` | ported | state:M-wall-room-mode-work, state:M-wall-room-mode-transition |
| `workshop_room_page` | ported | state:M-room-projection, state:M-room-fit |
| `workshop_scene` | ported | tests/test_write_text_prologue.py::test_scene_matches_golden, tests/test_write_text_prologue.py::test_time_budget |
| `workshop_scroll_stripe_devices` | deferred | #402: browser layout check without a declared state yet |
| `workshop_seat` | ported | state:M-phone-panel-seat-taken, state:M-phone-seat-taken-busy, state:M-phone-seat-taken-reclaimed, state:M-phone-panel-board, state:M-phone-mic-granted |
| `workshop_seat_qr_gate_hub` | ported | state:M-odesk-qr-gate-open, state:M-floor-qr-gate-open, state:M-floor-qr-gate-closed |
| `workshop_seat_reload` | ported | state:M-phone-seat-taken-reclaimed |
| `workshop_setting` | ported | plugins/setting_round/tests/test_setting_round.py::test_block_round_matches_golden |
| `workshop_setting_answer` | ported | plugins/setting_round/tests/test_setting_round.py::test_setting_answer_matches_golden |
| `workshop_setting_check` | ported | state:M-phone-panel-setting-check |
| `workshop_skin` | deferred | #402: port has no test for this pure function yet |
| `workshop_small_tables` | ported | scenario:small-table-2, scenario:small-table-3 |
| `workshop_sort` | ported | state:M-phone-panel-mic |
| `workshop_start_from_desk` | ported | state:M-odesk-q0-ready |
| `workshop_start_race` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_strings_file` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_table_grid_transition_live` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_table_views` | ported | state:M-phone-panel-interview-mic, state:M-phone-panel-timer, state:M-phone-panel-now, state:M-phone-panel-all, state:M-phone-panel-pick |
| `workshop_term_merge` | ported | plugins/merge_terms/tests/test_merge_terms.py::test_merge_matches_golden, plugins/merge_terms/tests/test_merge_terms.py::test_no_merge_below_threshold |
| `workshop_terms` | ported | state:M-wall-terms |
| `workshop_test_pages` | not-applicable | tests the original's own test tooling |
| `workshop_test_pages_hub` | not-applicable | tests the original's own test tooling |
| `workshop_textfiles` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_trace` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_trace_quiet_events` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_transcript_strip` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_vorstellen_mic_open` | ported | state:M-phone-panel-vorstellen |
| `workshop_wall` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_wall_cue_pointer` | ported | state:M-wall-hint-interview, state:M-wall-hint-feedback, state:M-wall-goodbye, state:M-wall-transition-time-travel |
| `workshop_wall_details` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_wall_embed_deadline` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_wall_empty_groups` | ported | state:M-wall-empty-groups, state:M-wall-no-empty-groups |
| `workshop_wall_english_fixture` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_wall_exclusion_zones` | not-applicable | tests original-only content |
| `workshop_wall_feedback_hint` | ported | state:M-wall-hint-feedback |
| `workshop_wall_feedback_look` | ported | state:M-wall-goodbye |
| `workshop_wall_feedback_step` | ported | state:M-wall-feedback |
| `workshop_wall_grid_transition_live` | ported | state:M-wall-transition-time-travel |
| `workshop_wall_login_line_live_browser` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_wall_mic_browser` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_wall_object_icon_browser` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_wall_overlap` | deferred | #402: browser layout check without a declared state yet |
| `workshop_wall_page` | ported | state:M-wall-empty |
| `workshop_wall_person_overlap` | deferred | #402: browser layout check without a declared state yet |
| `workshop_wall_person_symbol_browser` | deferred | #402: browser layout check without a declared state yet |
| `workshop_wall_persons` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_wall_poster_repel` | deferred | #402: port has no test for this pure function yet |
| `workshop_wall_poster_visible_timing` | ported | state:M-wall-posters |
| `workshop_wall_preview10` | not-applicable | tests the original's own test tooling |
| `workshop_wall_prologue` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_wall_prologue_hint` | ported | state:M-wall-hint-prologue |
| `workshop_wall_q0b_prego` | ported | state:M-wall-hint-login |
| `workshop_wall_repel` | deferred | #402: port has no test for this pure function yet |
| `workshop_wall_reset_browser` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_wall_room_look` | deferred | #402: room-look control path has no port test yet |
| `workshop_wall_room_look_graph_live` | deferred | #402: room-look control path has no port test yet |
| `workshop_wall_room_look_live` | deferred | #402: room-look control path has no port test yet |
| `workshop_wall_separators` | deferred | #402: browser layout check without a declared state yet |
| `workshop_wall_sky` | deferred | #402: port has no test for this pure function yet |
| `workshop_wall_sky_layer` | deferred | #402: browser layout check without a declared state yet |
| `workshop_wall_speaking_browser` | ported | state:M-wall-hint-none-speaking |
| `workshop_wall_static_imports` | not-applicable | tests the original's own test tooling |
| `workshop_wall_steps` | ported | state:M-wall-steps-band |
| `workshop_wall_style_tokens` | ported | surfaces/design/tests/test_no_hardcoded_colors.py::test_no_surface_stylesheet_hardcodes_a_colour |
| `workshop_wall_timer` | deferred | #402: browser layout check without a declared state yet |
| `workshop_wall_venue` | not-applicable | tests original-only content |
| `workshop_wall_venue_anchor` | not-applicable | tests original-only content |
| `workshop_wall_watchdog` | not-applicable | tests an internal mechanism with no visible state |
| `workshop_wall_wifi` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `workshop_wall_wifi_page` | deferred | #402: browser behaviour check without a declared state yet |
| `workshop_writing_scene` | ported | state:M-phone-scene-waiting, state:M-phone-scene-late, state:M-phone-scene-failed |
| `interview:bedarf_werkbank` | deferred | #402: no declared state or port test for this yet |
| `interview:begriffsboard_web` | ported | state:M-group-workbench-terms |
| `interview:buehne_markdown` | deferred | #402: port has no test for this pure function yet |
| `interview:buehne_markdown_js` | deferred | #402: port has no test for this pure function yet |
| `interview:buehne_nav_js` | ported | state:M-group-tab-cothinker |
| `interview:buehne_tafel_struktur` | deferred | #402: no declared state or port test for this yet |
| `interview:buehnenkarte` | not-applicable | tests a paid model prompt, not visible behaviour |
| `interview:dashboard_interviews_voll` | ported | state:M-monitor-interview-badge |
| `interview:fragen_auswertung` | ported | tests/test_interview_questions_long.py::test_question_evaluation_matches_golden |
| `interview:fragen_sortieren` | ported | state:M-group-workbench-questions |
| `interview:p2_livefix` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:phasen_summary_werkbank` | deferred | #402: no declared state or port test for this yet |
| `interview:roadmap` | ported | state:M-group-phase-pre, state:M-group-phase-1, state:M-group-phase-2, state:M-group-phase-3, state:M-group-phase-4, state:M-group-phase-5, state:M-group-phase-6, state:M-group-phase-7, state:M-group-phase-post |
| `interview:roadmap_werkbank` | deferred | #402: no declared state or port test for this yet |
| `interview:schaerfung_cothinker` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:ticker_status_lauf` | ported | state:M-ticker-status-running, state:M-ticker-status-stopped |
| `interview:web` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_auswahl` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_chat_buehne_link` | deferred | #402: port has no test for this pure function yet |
| `interview:web_dashboard_en` | deferred | #402: no declared state or port test for this yet |
| `interview:web_dashboard_fragen` | ported | state:M-monitor-attention |
| `interview:web_dashboard_gestalt` | ported | state:M-monitor-groups, state:M-monitor-no-groups, state:M-monitor-log-collapsed, state:M-monitor-progress-post |
| `interview:web_dashboard_token` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_dashboard_uebersetzung` | ported | state:M-monitor-translated |
| `interview:web_daten_werkbank` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_gestalt_css` | not-applicable | tests the original's own test tooling |
| `interview:web_koerper` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_kopfzeilen` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_skript` | deferred | #402: port has no test for this pure function yet |
| `interview:web_sprache` | deferred | #402: no declared state or port test for this yet |
| `interview:web_textbuch` | ported | state:M-group-tab-script |
| `interview:web_ticker` | ported | state:M-ticker-empty, state:M-ticker-newest, state:M-ticker-aged |
| `interview:web_vereint` | ported | state:M-group-tab-chat, state:M-group-no-chat, state:M-group-interview-button, state:M-group-discussion-button |
| `interview:web_vereint_auswahl_hash_js` | deferred | #402: port has no test for this pure function yet |
| `interview:web_vereint_bitgleich` | not-applicable | tests the original's own test tooling |
| `interview:web_vereint_cothinker_status` | ported | state:M-group-tab-cothinker-visible, state:M-group-tab-cothinker-hidden |
| `interview:web_vereint_js_syntax` | not-applicable | tests the original's own test tooling |
| `interview:web_vereint_nachladen` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:web_vereint_sprache` | deferred | #402: no declared state or port test for this yet |
| `interview:web_vereint_strom_js` | ported | state:M-group-interview-mode |
| `interview:web_vereint_textbuch_nachladen` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:werkbank_bitgleich` | not-applicable | tests the original's own test tooling |
| `interview:werkbank_gestalt` | not-applicable | tests the original's own test tooling |
| `interview:werkbank_post` | deferred | #402: asserts what a surface shows; no matrix row or scenario ports it yet |
| `interview:werkbank_schalter` | ported | state:M-group-workbench-editable, state:M-group-workbench-readonly |
| `interview:werkbank_vereint` | ported | state:M-group-tab-workbench |
| `interview:werkbank_web` | ported | state:M-group-workbench-interviews, state:M-group-workbench-frame |

Totals: ported 153, not-applicable 47, deferred 106
