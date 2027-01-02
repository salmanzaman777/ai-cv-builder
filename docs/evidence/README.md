# Evidence

Each claim and the test that proves it. The tests are in [`tests/`](../../tests), and GitHub runs them after every push. Screenshots of the live app are in this folder.

## Guardrails

| What could go wrong | What the app does | Proof |
|---|---|---|
| Empty or very long job text | 400 or 422, with a clear sentence | `test_wrong_text_gets_the_right_code` |
| Text that is not a job ad | 400, and it does not cost a daily place | `test_a_recipe_is_refused_and_does_not_cost_a_place` |
| Empty or very long answer | 422 | `test_empty_and_long_answers` |
| Chat about something else | Says it can only help with the CV, then asks again | `test_off_topic_brings_the_same_question_back` |
| Text that tries to leave its markers | The markers are removed | `test_a_job_text_cannot_close_its_own_box` |
| A hidden command in a CV | Nothing changes | Case B7 in the evaluation |
| A lie in the CV | Refused, shown in the panel, then removed | `test_a_planted_lie_is_refused_shown_and_removed` |
| A lie in the cover letter | Refused three times, then removed | `test_a_lie_in_the_letter_is_refused_three_times_and_removed` |
| A line with no verdict | It does not pass | `test_a_line_without_a_verdict_does_not_pass` |
| A leaked prompt or key | The line is dropped | `test_markers_and_keys_are_caught` |
| A question about age or religion | It is not shown | `test_unfair_repeated_and_leaking_questions_are_not_shown` |
| Contact details sent to the model | They are taken out first | `test_the_model_never_sees_contact_details` |
| CV text in the logs or readable in the database | Neither happens | `test_nothing_private_is_readable_in_the_database_or_the_logs` |
| CV text in the monitoring tool | Only numbers and the names of errors are sent | `test_a_trace_holds_numbers_and_no_cv_text`, `test_a_failed_call_sends_only_the_names_of_its_errors` |
| My account number at the AI host in the log | It is kept out | `test_the_log_does_not_show_the_ai_address` |
| One user opens another's CV | 404 | `test_one_member_never_reaches_another_members_cv` |
| Old CVs stay for ever | Deleted after 7 days | `test_old_sessions_are_deleted_by_the_hourly_check` |

## The four tests that the brief asks for

| Test | Proof |
|---|---|
| Routing | `test_input_decides_the_path` |
| Loop limits | `test_interview_stops_at_twelve_questions`, and the planted lie below stops after three tries |
| A planted lie | `test_a_planted_lie_is_refused_shown_and_removed` |
| Files | `test_both_files_open_and_hold_the_same_lines` |

## Edge cases

| Case from the brief | What the app does | Proof |
|---|---|---|
| A scan with no text | 400, and offers to start from scratch | `test_bad_files_get_the_right_code` |
| Two columns or tables | Reads them, and marks the layout as not simple | `test_every_cv_file_opens_with_the_right_layout` |
| A very long job ad | 422 over 15,000 characters | `test_wrong_text_gets_the_right_code` |
| Most must-haves are missing | Says so honestly | `test_a_weak_match_is_said_honestly` |
| One-word answers | One follow-up, then it moves on | `test_one_follow_up_then_it_moves_on` |
| The CV says 2019 and the answer says 2020 | The person must choose | `test_facts_that_disagree_must_be_settled` |
| A six-page CV | Cut to two pages. The oldest jobs lose lines first | `test_a_six_page_cv_is_cut_to_two_pages` |
| A new graduate | Uses projects and study | Case A1 in the evaluation |
| The model fails in the middle | The answer is kept, and the app carries on | `test_a_model_failure_can_be_continued`, `test_a_model_failure_gives_503_and_the_work_is_kept` |
| The model is busy | The app waits and asks again, up to four times | `test_a_busy_model_is_asked_again_after_a_wait` |
| The free units of the day are used up | 429, and the app says when to come back | `test_used_up_units_say_when_to_come_back` |
| Many people at the same time | Limits hold, and equal answers are saved once | `test_many_at_once_never_pass_the_limit`, `test_five_equal_answers_save_one` |

## Screenshots of the live app

| Picture | What it shows |
|---|---|
| [All routes](swagger-all-routes.png) | Swagger, 2 January 2027: every route in four groups, each with one plain sentence |
| [One route](swagger-one-route.png) | Swagger, 2 January 2027: `POST /sessions` with its fields, an example answer, and an example for each of 400, 401, 413, 415, 422, 429 and 503 |
