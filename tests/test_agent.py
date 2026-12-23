"""HirePilot engine tests. Author: Aryanmouli Cherupalli."""

import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "desktop"))
from agent import blank_state, find_skills, handle  # noqa: E402

NOW = datetime(2026, 12, 23, 9, 30)


def run(state, command, now=NOW):
    return handle(state, command, now=now)


def seeded():
    state = blank_state()
    run(state, "remember my skills are Java, Python, React, AWS, PostgreSQL")
    run(state, "add job: Backend Engineer at Acme in Remote salary 110000")
    return state


def test_help_lists_commands():
    assert "add job" in run(blank_state(), "help")["reply"]


def test_remember_and_view_memory():
    state = blank_state()
    run(state, "remember my target role is Backend Engineer")
    assert "Backend Engineer" in run(state, "what do you remember")["reply"]


def test_add_job_parses_role_company_location_salary():
    state = seeded()
    job = state["jobs"][0]
    assert job["role"] == "Backend Engineer"
    assert job["company"] == "Acme"
    assert job["location"] == "Remote"
    assert job["salary"] == 110000
    assert job["status"] == "saved"


def test_add_job_without_company_is_honest():
    result = run(blank_state(), "add job: Backend Engineer")
    assert result["verified"] is False
    assert "company" in result["reply"]


def test_duplicate_job_not_added_twice():
    state = seeded()
    result = run(state, "add job: Backend Engineer at Acme in Remote")
    assert "Already tracked" in result["reply"]
    assert len(state["jobs"]) == 1


def test_list_jobs_groups_by_status():
    state = seeded()
    run(state, "mark Acme as applied")
    reply = run(state, "list jobs")["reply"]
    assert "Applied:" in reply and "Acme" in reply


def test_list_jobs_filter():
    state = seeded()
    assert "No jobs tracked with status applied" in run(
        state, "jobs applied")["reply"]


def test_mark_status_and_verify():
    state = seeded()
    result = run(state, "mark Acme as interviewing")
    assert result["verified"] is True
    assert state["jobs"][0]["status"] == "interviewing"


def test_mark_unknown_job_fails_honestly():
    result = run(seeded(), "mark Nobody as applied")
    assert result["verified"] is False


def test_mark_bad_status_fails_honestly():
    result = run(seeded(), "mark Acme as flying")
    assert result["verified"] is False
    assert "saved, applied" in result["reply"]


def test_attach_jd_scores_match():
    state = seeded()
    result = run(state, "attach jd to Acme: We need Java, Spring Boot, "
                        "PostgreSQL, Docker and Kubernetes.")
    assert "40%" in result["reply"]
    assert state["jobs"][0]["matchScore"] == 40


def test_match_without_jd_refuses_to_invent():
    result = run(seeded(), "match Acme")
    assert result["verified"] is False
    assert "will not invent" in result["reply"]


def test_match_without_skills_asks_first():
    state = blank_state()
    run(state, "add job: Backend Engineer at Acme")
    result = run(state, "attach jd to Acme: Java and Python wanted.")
    assert "do not know your skills" in result["reply"]
    assert state["jobs"][0]["matchScore"] is None


def test_analyze_jd_standalone():
    state = seeded()
    result = run(state, "analyze jd: Java, Python, Go and Rust.")
    assert "50%" in result["reply"]


def test_find_skills_dedupes_contained():
    skills = find_skills("React Native and Spring Boot with Java")
    assert "react native" in skills and "react" not in skills
    assert "spring boot" in skills and "spring" not in skills


def test_tailor_checklist_uses_stored_jd():
    state = seeded()
    run(state, "attach jd to Acme: Java, Docker and Kubernetes.")
    reply = run(state, "tailor checklist for Acme")["reply"]
    assert "java" in reply and "docker" in reply
    assert "Never invent" in reply


def test_prep_interview_skill_questions():
    state = seeded()
    run(state, "attach jd to Acme: Java and PostgreSQL.")
    reply = run(state, "prep interview for Acme")["reply"]
    assert "java" in reply and "Tell me about yourself" in reply


def test_cover_note_is_draft_only():
    state = seeded()
    run(state, "remember my name is Aryan")
    reply = run(state, "draft cover note for Acme")["reply"]
    assert "never sends" in reply and "Aryan" in reply


def test_follow_up_due_after_seven_days():
    state = seeded()
    run(state, "mark Acme as applied")
    assert "No application follow ups" in run(
        state, "who should I follow up with")["reply"]
    later = NOW + timedelta(days=8)
    assert "Acme" in run(state, "who should I follow up with",
                         now=later)["reply"]


def test_funnel_stats_counts_and_rate():
    state = seeded()
    run(state, "add job: Frontend Engineer at Beta in Austin")
    run(state, "mark Acme as interviewing")
    run(state, "mark Beta as applied")
    reply = run(state, "funnel stats")["reply"]
    assert "interviewing: 1" in reply
    assert "Interview rate so far: 50%" in reply


def test_salary_check_inside_and_outside():
    state = seeded()
    run(state, "remember my salary range is 80000 to 130000")
    assert "inside" in run(state, "check salary 110000")["reply"]
    assert "below" in run(state, "check salary 60000")["reply"]
    assert "above" in run(state, "check salary 150000")["reply"]


def test_salary_check_without_range_asks():
    assert run(seeded(), "check salary 110000")["verified"] is False


def test_delete_all_jobs_needs_approval():
    state = seeded()
    result = run(state, "delete all jobs")
    assert "Approval #1" in result["reply"]
    assert len(state["jobs"]) == 1
    run(state, "approve 1")
    assert state["jobs"] == []


def test_reject_approval_changes_nothing():
    state = seeded()
    run(state, "delete all jobs")
    run(state, "reject 1")
    assert len(state["jobs"]) == 1


def test_snooze_and_edit_approval():
    state = seeded()
    run(state, "clear memory")
    assert "snoozed" in run(state, "snooze approval 1")["reply"]
    assert "edited" in run(state, "edit approval 1 keep skills")["reply"]
    run(state, "approve 1")
    assert state["preferences"] == {}


def test_approval_expires_after_48_hours():
    state = seeded()
    run(state, "delete all jobs")
    later = NOW + timedelta(hours=49)
    result = run(state, "approve 1", now=later)
    assert result["verified"] is False
    assert len(state["jobs"]) == 1


def test_reminder_tomorrow_9am():
    state = blank_state()
    result = run(state, "remind me tomorrow at 9am to follow up with Acme")
    assert "follow up with Acme" in result["reply"]
    assert state["reminders"][0]["due"].startswith("2026-12-24T09:00")
    run(state, "done reminder 1")
    assert "No open reminders" in run(state, "reminders")["reply"]


def test_follow_up_tracking_open_until_closed():
    state = blank_state()
    run(state, "follow up: email the Acme recruiter")
    assert "Acme recruiter" in run(state, "follow ups")["reply"]
    run(state, "close follow up 1")
    assert "No open follow ups" in run(state, "follow ups")["reply"]


def test_briefing_covers_pipeline_and_target():
    state = seeded()
    run(state, "remember my target role is Backend Engineer")
    reply = run(state, "briefing")["reply"]
    assert "Daily job hunt briefing" in reply
    assert "Target role: Backend Engineer" in reply


def test_job_details():
    state = seeded()
    reply = run(state, "job details Acme")["reply"]
    assert "Backend Engineer at Acme" in reply
    assert "attached: no" in reply


def test_voice_fallback_plain():
    assert "typed" in run(blank_state(), "voice input please")["reply"]


def test_offline_demo_mode_honest(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    result = run(blank_state(), "what is the best company in the world")
    assert result["mode"] == "demo"
    assert "Offline demo mode" in result["reply"]


def test_fake_key_falls_back_to_demo(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-test")
    result = run(blank_state(), "tell me a hiring secret")
    assert result["mode"] == "demo"
    assert "Offline demo mode" in result["reply"]


def test_gemini_text_path_live():
    result = handle(blank_state(), "any tips", now=NOW,
                    gemini_text="Tailor every application.")
    assert result["mode"] == "live"
    assert "Tailor" in result["reply"]
