"""HirePilot Agent engine. Author: Aryanmouli Cherupalli.

A Jarvis like job hunt assistant. Plain language commands run a real
agent loop: understand the request, plan the tool call, use the tool,
verify against stored state, and report back. Tools: job pipeline
tracking with statuses, job description skill matching against your
remembered skills, resume tailoring checklists, interview preparation,
cover note drafts that are never sent, follow up due detection, funnel
statistics, salary range checks, preference memory you can view and
clear, an approval inbox for destructive actions, reminders, follow
up tracking, and a daily briefing.

Gemini governs general questions when GEMINI_API_KEY is set in the
environment. With no working key the agent runs in clearly labelled
offline demo mode and every local tool still works. Nothing is ever
sent or submitted anywhere by this agent.
"""

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta

STATUSES = ["saved", "applied", "interviewing", "offer", "rejected"]
STATUS_ALIASES = {
    "saved": "saved", "save": "saved",
    "applied": "applied", "apply": "applied", "submitted": "applied",
    "interviewing": "interviewing", "interview": "interviewing",
    "offer": "offer", "offered": "offer",
    "rejected": "rejected", "rejection": "rejected", "closed": "rejected",
}

SKILL_DICTIONARY = [
    "java", "python", "javascript", "typescript", "react", "angular", "vue",
    "node.js", "spring boot", "django", "flask", "fastapi", "express",
    "postgresql", "postgres", "mysql", "mongodb", "redis", "dynamodb",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ci/cd",
    "jenkins", "github actions", "rest", "graphql", "microservices",
    "kafka", "rabbitmq", "sql", "nosql", "html", "css", "git", "linux",
    "machine learning", "deep learning", "nlp", "llm", "rag", "langchain",
    "pytorch", "tensorflow", "scikit-learn", "pandas", "numpy", "spark",
    "hadoop", "airflow", "tableau", "power bi", "excel", "agile", "scrum",
    "unit testing", "jest", "pytest", "selenium", "cypress", "kotlin",
    "swift", "android", "ios", "flutter", "react native", "go", "rust",
    "c++", "c#", ".net", "php", "ruby", "scala", "elasticsearch",
    "system design", "data structures", "algorithms", "oop", "tdd",
    "oauth", "jwt", "websockets", "grpc", "firebase", "supabase",
    "vector database", "pinecone", "prompt engineering", "generative ai",
    "spring", "hibernate", "maven", "gradle", "webpack", "tailwind",
    "next.js", "redux", "zustand", "prisma", "typeorm", "sequelize",
]

HELP_TEXT = """HirePilot commands (plain words work):
- add job: Backend Engineer at Acme in Remote salary 110000
- list jobs | pipeline | jobs applied
- mark Acme as applied | interviewing | offer | rejected | saved
- job details Acme
- remember my skills are Java, Python, React, AWS
- remember my target role is Backend Engineer
- remember my salary range is 80000 to 130000
- attach jd to Acme: <paste the job description>
- match Acme | analyze jd: <paste the job description>
- tailor checklist for Acme
- prep interview for Acme
- draft cover note for Acme
- who should I follow up with | funnel stats
- check salary 120000
- what do you remember | clear memory (needs approval)
- delete all jobs (needs approval) | approvals | approve 1 | reject 1
- remind me tomorrow at 9am to follow up with Acme
- reminders | done reminder 1
- follow up: email the Acme recruiter | follow ups | close follow up 1
- briefing | help
General questions go to Gemini when GEMINI_API_KEY is set; without a
working key HirePilot says plainly that it is in offline demo mode.
HirePilot never sends or submits anything for you."""


def blank_state():
    return {
        "preferences": {},
        "jobs": [],
        "reminders": [],
        "followUps": [],
        "approvals": [],
        "counters": {"job": 0, "reminder": 0, "followUp": 0, "approval": 0},
    }


def load_state(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        state = blank_state()
        state.update(data)
        return state
    except (OSError, ValueError):
        return blank_state()


def save_state(path, state):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2)


def _now(now=None):
    return now or datetime.now()


def _iso(moment):
    return moment.isoformat(timespec="seconds")


def _parse_iso(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _next_id(state, kind):
    state["counters"][kind] += 1
    return state["counters"][kind]


def _result(state, tool, plan, reply, verified=True, mode="demo"):
    return {"state": state, "tool": tool, "plan": plan, "reply": reply,
            "verified": verified, "mode": mode}


def _skills_of(state):
    raw = state["preferences"].get("skills", "")
    return [s.strip().lower() for s in raw.split(",") if s.strip()]


def find_skills(text):
    lowered = " " + text.lower() + " "
    found = []
    for skill in SKILL_DICTIONARY:
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            found.append(skill)
    return [s for s in found
            if not any(s != other and s in other for other in found)]


def match_report(state, jd_text, label):
    jd_skills = find_skills(jd_text)
    mine = _skills_of(state)
    if not jd_skills:
        return ("I could not find recognised skills in that job "
                "description, so I will not invent a match score. Paste "
                "the full description and try again."), None
    if not mine:
        return ("I do not know your skills yet, so I cannot score this "
                "honestly. First say: remember my skills are Java, "
                "Python, React. Skills I found in the description: "
                + ", ".join(jd_skills) + "."), None
    matched = [s for s in jd_skills if s in mine]
    missing = [s for s in jd_skills if s not in mine]
    score = round(100 * len(matched) / len(jd_skills))
    lines = [
        f"Match for {label}: {score}% ({len(matched)} of "
        f"{len(jd_skills)} description skills are in your remembered "
        "skills).",
        "Matched: " + (", ".join(matched) if matched else "none"),
        "Missing: " + (", ".join(missing) if missing else "none"),
    ]
    if missing:
        lines.append(
            "Honest note: missing means not in your remembered skills. "
            "If you truly have one, add it to your skills; never claim "
            "a skill you do not have.")
    return "\n".join(lines), score


def find_job(state, name):
    name = name.strip().lower().strip(".")
    for job in state["jobs"]:
        if job["company"].lower() == name:
            return job
    for job in state["jobs"]:
        if name and (name in job["company"].lower()
                     or name in job["role"].lower()):
            return job
    return None


def _job_line(job):
    bits = [f"{job['role']} at {job['company']} [{job['status']}]"]
    if job.get("location"):
        bits.append(job["location"])
    if job.get("salary"):
        bits.append(f"salary {job['salary']}")
    if job.get("matchScore") is not None:
        bits.append(f"match {job['matchScore']}%")
    return " | ".join(bits)


def _expire_approvals(state, now):
    for approval in state["approvals"]:
        if approval["status"] == "pending":
            created = _parse_iso(approval["createdAt"])
            if created and now - created > timedelta(hours=48):
                approval["status"] = "expired"


def _add_approval(state, now, kind, title, risk, consequence):
    approval = {
        "id": _next_id(state, "approval"), "kind": kind, "title": title,
        "risk": risk, "consequence": consequence, "status": "pending",
        "createdAt": _iso(now), "snoozedUntil": None,
    }
    state["approvals"].append(approval)
    return approval


def _approval_reply(approval):
    return (f"Approval #{approval['id']} created and waiting in your "
            f"inbox. Risk: {approval['risk']}. "
            f"{approval['consequence']} Nothing has happened yet. "
            f"Say approve {approval['id']}, reject {approval['id']}, "
            f"or snooze approval {approval['id']}.")


def follow_ups_due(state, now):
    due = []
    for job in state["jobs"]:
        if job["status"] in ("applied", "interviewing"):
            since = _parse_iso(job.get("statusSince") or job["addedAt"])
            if since and now - since >= timedelta(days=7):
                days = (now - since).days
                due.append(f"{job['role']} at {job['company']} "
                           f"({job['status']} {days} day(s) ago, a polite "
                           "follow up is reasonable)")
    return due


def briefing(state, now):
    lines = ["Daily job hunt briefing"]
    counts = {s: sum(1 for j in state["jobs"] if j["status"] == s)
              for s in STATUSES}
    lines.append("Pipeline: " + ", ".join(
        f"{counts[s]} {s}" for s in STATUSES) + ".")
    due = follow_ups_due(state, now)
    if due:
        lines.append("Follow up due:")
        lines.extend("  - " + item for item in due)
    else:
        lines.append("No application follow ups are due right now.")
    open_reminders = [r for r in state["reminders"] if not r["done"]]
    if open_reminders:
        lines.append("Reminders:")
        for reminder in open_reminders:
            lines.append(f"  - {reminder['title']} (due "
                         f"{reminder['due'][:16].replace('T', ' ')})")
    open_follow = [f for f in state["followUps"] if not f["done"]]
    if open_follow:
        lines.append("Open follow ups:")
        lines.extend(f"  - {f['title']}" for f in open_follow)
    pending = [a for a in state["approvals"] if a["status"] == "pending"]
    if pending:
        lines.append(f"{len(pending)} approval(s) waiting. Say approvals.")
    target = state["preferences"].get("target role")
    if target:
        lines.append(f"Target role: {target}.")
    return "\n".join(lines)


def _parse_reminder_time(text, now):
    lowered = text.lower()
    day_offset = 1 if "tomorrow" in lowered else 0
    hour, minute = 9, 0
    match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", lowered)
    if match and ("am" in lowered or "pm" in lowered or ":" in lowered):
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        suffix = match.group(3)
        if suffix == "pm" and hour < 12:
            hour += 12
        if suffix == "am" and hour == 12:
            hour = 0
    due = (now + timedelta(days=day_offset)).replace(
        hour=hour, minute=minute, second=0, microsecond=0)
    if day_offset == 0 and due <= now:
        due += timedelta(days=1)
    return due


def _gemini_answer(question, preferences):
    key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    prompt = (
        "You are HirePilot, a job hunt assistant built by Aryanmouli "
        "Cherupalli. Answer in plain words, never invent facts about a "
        "company or a job posting, and say clearly when you are unsure. "
        f"User preferences: {json.dumps(preferences)}.\n\nUser: {question}")
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent",
        data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}
                        ).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["candidates"][0]["content"]["parts"][0]["text"]
    except (urllib.error.URLError, KeyError, IndexError, ValueError):
        return None


def handle(state, command, now=None, gemini_text=None):
    now = _now(now)
    text = (command or "").strip()
    lowered = text.lower()
    _expire_approvals(state, now)

    def result(tool, plan, reply, verified=True, mode="demo"):
        return _result(state, tool, plan, reply, verified, mode)

    if not text or lowered in ("help", "commands", "what can you do"):
        return result("help", "show the command list", HELP_TEXT)

    if lowered in ("briefing", "daily briefing", "morning briefing"):
        return result("briefing", "build the daily briefing from stored state",
                      briefing(state, now))

    match = re.match(r"remember (?:that )?(?:my )?(.+?) (?:is|are) (.+)",
                     text, re.I | re.S)
    if match:
        key_name = match.group(1).strip().lower()
        value = match.group(2).strip().rstrip(".")
        state["preferences"][key_name] = value
        verified = state["preferences"].get(key_name) == value
        return result("memory", f"store preference '{key_name}' and verify",
                      f"Remembered: your {key_name} "
                      f"{'are' if key_name.endswith('s') else 'is'} "
                      f"{value}. Verified in memory.", verified)

    if lowered in ("what do you remember", "show memory", "my preferences",
                   "memory"):
        if not state["preferences"]:
            return result("memory", "read stored preferences",
                          "I remember nothing yet. Try: remember my skills "
                          "are Java, Python, React")
        lines = ["What I remember:"]
        lines.extend(f"  - {k}: {v}"
                     for k, v in sorted(state["preferences"].items()))
        return result("memory", "read stored preferences", "\n".join(lines))

    if lowered in ("clear memory", "forget everything", "forget memory"):
        approval = _add_approval(
            state, now, "clear-memory", "Clear all remembered preferences",
            "medium",
            "If approved, every remembered preference is deleted. "
            "Jobs, reminders and follow ups stay.")
        return result("approval", "gate memory clearing behind approval",
                      _approval_reply(approval))

    match = re.match(r"(?:add|track|save) job:?\s+(.+)", text, re.I | re.S)
    if match:
        rest = match.group(1).strip()
        salary = None
        salary_match = re.search(r"salary\s*\$?([\d,]+)", rest, re.I)
        if salary_match:
            salary = int(salary_match.group(1).replace(",", ""))
            rest = (rest[:salary_match.start()]
                    + rest[salary_match.end():]).strip(" ,")
        location = ""
        loc_match = re.search(r"\bin\s+([A-Za-z][A-Za-z .]*)$", rest)
        if loc_match and " at " in rest[:loc_match.start()]:
            location = loc_match.group(1).strip()
            rest = rest[:loc_match.start()].strip(" ,")
        role, company = rest, ""
        at_match = re.match(r"(.+?)\s+at\s+(.+)", rest, re.I | re.S)
        if at_match:
            role = at_match.group(1).strip()
            company = at_match.group(2).strip().rstrip(".")
        if not company:
            return result("add-job", "parse role and company",
                          "I need a company to track this honestly. Try: "
                          "add job: Backend Engineer at Acme in Remote "
                          "salary 110000", verified=False)
        existing = find_job(state, company)
        if existing and existing["role"].lower() == role.lower():
            return result("add-job", "check for a duplicate first",
                          f"Already tracked, so I did not duplicate it: "
                          f"{_job_line(existing)}.")
        job = {"id": _next_id(state, "job"), "role": role,
               "company": company, "location": location, "salary": salary,
               "status": "saved", "jd": "", "matchScore": None,
               "addedAt": _iso(now), "statusSince": _iso(now)}
        state["jobs"].append(job)
        verified = find_job(state, company) is job
        return result("add-job", "store the job and verify it is tracked",
                      f"Tracked and verified: {_job_line(job)}. "
                      f"{len(state['jobs'])} job(s) in your pipeline.",
                      verified)

    match = re.match(r"(?:list jobs|pipeline|my jobs|show jobs|jobs)"
                     r"(?:\s+(\w+))?$", lowered)
    if match:
        status_filter = STATUS_ALIASES.get(match.group(1) or "")
        jobs = [j for j in state["jobs"]
                if not status_filter or j["status"] == status_filter]
        if not jobs:
            scope = f" with status {status_filter}" if status_filter else ""
            return result("list-jobs", "read the pipeline",
                          f"No jobs tracked{scope} yet. Try: add job: "
                          "Backend Engineer at Acme in Remote")
        lines = [f"Your pipeline ({len(jobs)} job(s)):"]
        for status in STATUSES:
            group = [j for j in jobs if j["status"] == status]
            if group:
                lines.append(f"{status.capitalize()}:")
                lines.extend("  - " + _job_line(j) for j in group)
        return result("list-jobs", "read the pipeline", "\n".join(lines))

    match = re.match(r"mark (.+?) as (\w+)$", text, re.I)
    if match:
        job = find_job(state, match.group(1))
        status = STATUS_ALIASES.get(match.group(2).lower())
        if not job:
            return result("mark", "find the job first",
                          f"I cannot find a tracked job matching "
                          f"'{match.group(1)}'. Say list jobs.",
                          verified=False)
        if not status:
            return result("mark", "validate the status",
                          "Status must be one of: saved, applied, "
                          "interviewing, offer, rejected.",
                          verified=False)
        job["status"] = status
        job["statusSince"] = _iso(now)
        verified = find_job(state, job["company"])["status"] == status
        extra = ""
        if status == "applied":
            extra = (" I will flag a follow up as due after 7 days "
                     "with no change.")
        return result("mark", "update the status and verify",
                      f"Updated and verified: {_job_line(job)}.{extra}",
                      verified)

    match = re.match(r"(?:job details|details for|show job)\s+(.+)", text, re.I)
    if match:
        job = find_job(state, match.group(1))
        if not job:
            return result("details", "find the job",
                          "I cannot find that job. Say list jobs.",
                          verified=False)
        lines = [_job_line(job),
                 f"Added: {job['addedAt'][:10]}. Status since: "
                 f"{job['statusSince'][:10]}.",
                 "Job description attached: "
                 + ("yes" if job["jd"] else "no. Say: attach jd to "
                    f"{job['company']}: <paste it>")]
        return result("details", "read the stored job", "\n".join(lines))

    match = re.match(r"attach jd to (.+?):\s*(.+)", text, re.I | re.S)
    if match:
        job = find_job(state, match.group(1))
        if not job:
            return result("attach-jd", "find the job",
                          "I cannot find that job. Add it first, then "
                          "attach the description.", verified=False)
        job["jd"] = match.group(2).strip()
        report, score = match_report(state, job["jd"],
                                     f"{job['role']} at {job['company']}")
        if score is not None:
            job["matchScore"] = score
        verified = bool(job["jd"])
        return result("attach-jd", "store the description and score it",
                      f"Description attached to {job['company']} and "
                      f"verified.\n{report}", verified)

    match = re.match(r"(?:match|score)\s+(.+)", text, re.I)
    if match and not lowered.startswith("match jd"):
        job = find_job(state, match.group(1))
        if not job:
            return result("match", "find the job",
                          "I cannot find that job. Say list jobs.",
                          verified=False)
        if not job["jd"]:
            return result("match", "check for a stored description",
                          f"No job description is attached to "
                          f"{job['company']} yet, so I will not invent a "
                          f"score. Say: attach jd to {job['company']}: "
                          "<paste it>", verified=False)
        report, score = match_report(state, job["jd"],
                                     f"{job['role']} at {job['company']}")
        if score is not None:
            job["matchScore"] = score
        return result("match", "score description skills against memory",
                      report, score is not None)

    match = re.match(r"(?:analyze|analyse) (?:jd|job description):?\s*(.+)",
                     text, re.I | re.S)
    if match:
        report, score = match_report(state, match.group(1),
                                     "this job description")
        return result("match", "score description skills against memory",
                      report, score is not None)

    match = re.match(r"(?:tailor checklist|tailoring checklist) for (.+)",
                     text, re.I)
    if match:
        job = find_job(state, match.group(1))
        if not job:
            return result("tailor", "find the job",
                          "I cannot find that job. Say list jobs.",
                          verified=False)
        if not job["jd"]:
            return result("tailor", "check for a stored description",
                          f"Attach the description first so the checklist "
                          f"is honest: attach jd to {job['company']}: "
                          "<paste it>", verified=False)
        jd_skills = find_skills(job["jd"])
        mine = _skills_of(state)
        matched = [s for s in jd_skills if s in mine]
        missing = [s for s in jd_skills if s not in mine]
        lines = [f"Tailoring checklist for {job['role']} at "
                 f"{job['company']}:"]
        lines.append("Put these matched skills where a reader sees them "
                     "first: " + (", ".join(matched) or "none matched yet"))
        lines.append("Mirror the description wording for those skills "
                     "in your summary and bullets, with real metrics "
                     "only. Never invent a number.")
        if missing:
            lines.append("Missing from your remembered skills: "
                         + ", ".join(missing)
                         + ". Add one only if you truly have it; "
                         "otherwise be ready to talk about learning it.")
        lines.append("Name the exact role and company in your summary.")
        lines.append("Check the tailored file name before you apply, "
                     "and keep this version for this job only.")
        return result("tailor", "build the checklist from stored skills",
                      "\n".join(lines))

    match = re.match(r"(?:prep interview|interview prep|prepare interview)"
                     r" for (.+)", text, re.I)
    if match:
        job = find_job(state, match.group(1))
        if not job:
            return result("prep", "find the job",
                          "I cannot find that job. Say list jobs.",
                          verified=False)
        skills = find_skills(job["jd"]) if job["jd"] else []
        lines = [f"Interview prep for {job['role']} at {job['company']}:"]
        lines.append("1. Tell me about yourself, aimed at this role.")
        lines.append("2. Why this company, in one honest sentence each "
                     "for the product, the team and the work.")
        for index, skill in enumerate(skills[:4], start=3):
            lines.append(f"{index}. A real project where you used "
                         f"{skill}: the problem, your part, the result.")
        lines.append("Prepare two questions of your own about the "
                     "team, the roadmap and how success is measured.")
        if not skills:
            lines.append("Attach the job description and I will add "
                         "skill questions from its own words.")
        return result("prep", "build prep from the stored description",
                      "\n".join(lines))

    match = re.match(r"(?:draft cover note|cover note|draft cover letter)"
                     r" for (.+)", text, re.I)
    if match:
        job = find_job(state, match.group(1))
        if not job:
            return result("cover", "find the job",
                          "I cannot find that job. Say list jobs.",
                          verified=False)
        name = state["preferences"].get("name", "[your name]")
        skills = find_skills(job["jd"]) if job["jd"] else _skills_of(state)
        mine = _skills_of(state)
        matched = [s for s in skills if s in mine][:4] or mine[:4]
        lines = [
            f"Draft cover note for {job['role']} at {job['company']} "
            "(draft only, HirePilot never sends anything):",
            "",
            f"Hello {job['company']} team,",
            "",
            f"I am applying for the {job['role']} role. My strongest "
            "match for your description is "
            + (", ".join(matched) if matched else "[your matched skills]")
            + ", and I would bring [one real result with a real number] "
            "to your team.",
            "",
            "I would welcome a short call to talk about the role.",
            "",
            f"Thank you for your time,\n{name}",
            "",
            "Fill every bracket with something true before you use it.",
        ]
        return result("cover", "draft from stored job and skills",
                      "\n".join(lines))

    if lowered in ("who should i follow up with", "follow up due",
                   "follow ups due", "who do i follow up with"):
        due = follow_ups_due(state, now)
        if not due:
            return result("follow-due", "check application ages",
                          "No application follow ups are due. I flag "
                          "applied or interviewing jobs after 7 days "
                          "with no status change.")
        lines = ["Follow up due:"]
        lines.extend("  - " + item for item in due)
        return result("follow-due", "check application ages",
                      "\n".join(lines))

    if lowered in ("funnel stats", "stats", "my stats", "funnel"):
        counts = {s: sum(1 for j in state["jobs"] if j["status"] == s)
                  for s in STATUSES}
        total = len(state["jobs"])
        lines = [f"Funnel stats ({total} job(s) tracked):"]
        lines.extend(f"  - {s}: {counts[s]}" for s in STATUSES)
        applied_ever = sum(counts[s] for s in
                           ("applied", "interviewing", "offer", "rejected"))
        if applied_ever:
            rate = round(100 * (counts["interviewing"] + counts["offer"])
                         / applied_ever)
            lines.append(f"Interview rate so far: {rate}% of jobs that "
                         "left the saved stage.")
        else:
            lines.append("No applications yet, so no interview rate to "
                         "report honestly.")
        return result("stats", "count the stored pipeline",
                      "\n".join(lines))

    match = re.match(r"check salary \$?([\d,]+)", lowered)
    if match:
        amount = int(match.group(1).replace(",", ""))
        raw = state["preferences"].get("salary range", "")
        numbers = [int(n.replace(",", ""))
                   for n in re.findall(r"[\d,]+", raw)]
        if len(numbers) < 2:
            return result("salary", "read the remembered range",
                          "I do not know your salary range yet. Say: "
                          "remember my salary range is 80000 to 130000",
                          verified=False)
        low, high = min(numbers), max(numbers)
        if amount < low:
            verdict = f"below your range ({low} to {high})"
        elif amount > high:
            verdict = f"above your range ({low} to {high})"
        else:
            verdict = f"inside your range ({low} to {high})"
        return result("salary", "compare with the remembered range",
                      f"{amount} is {verdict}.")

    if lowered in ("delete all jobs", "clear jobs", "remove all jobs"):
        approval = _add_approval(
            state, now, "delete-jobs",
            f"Delete all {len(state['jobs'])} tracked job(s)", "high",
            "If approved, every tracked job and its description is "
            "deleted. This cannot be undone.")
        return result("approval", "gate job deletion behind approval",
                      _approval_reply(approval))

    if lowered in ("approvals", "approval inbox", "pending approvals"):
        pending = [a for a in state["approvals"] if a["status"] == "pending"]
        if not pending:
            return result("approvals", "read the approval inbox",
                          "Your approval inbox is empty.")
        lines = ["Approval inbox:"]
        for approval in pending:
            lines.append(f"  #{approval['id']} [{approval['risk']} risk] "
                         f"{approval['title']}. "
                         f"{approval['consequence']}")
        return result("approvals", "read the approval inbox",
                      "\n".join(lines))

    match = re.match(r"(approve|reject|snooze approval|edit approval) "
                     r"#?(\d+)(?:\s+(.+))?", lowered)
    if match:
        action = match.group(1)
        approval_id = int(match.group(2))
        approval = next((a for a in state["approvals"]
                         if a["id"] == approval_id), None)
        if not approval or approval["status"] != "pending":
            return result("approval", "find a pending approval",
                          f"No pending approval #{approval_id}. Say "
                          "approvals.", verified=False)
        if action == "reject":
            approval["status"] = "rejected"
            return result("approval", "reject and verify nothing ran",
                          f"Approval #{approval_id} rejected. Nothing "
                          "was changed.")
        if action == "snooze approval":
            approval["snoozedUntil"] = _iso(now + timedelta(hours=24))
            return result("approval", "snooze for 24 hours",
                          f"Approval #{approval_id} snoozed for 24 "
                          "hours. It still expires 48 hours after it "
                          "was created.")
        if action == "edit approval":
            note = (match.group(3) or "").strip()
            if not note:
                return result("approval", "read the edit note",
                              "Say what to change, for example: edit "
                              f"approval {approval_id} keep the Acme job",
                              verified=False)
            approval["title"] += f" (edited: {note})"
            return result("approval", "record the edit on the request",
                          f"Approval #{approval_id} edited: "
                          f"{approval['title']}. It still needs your "
                          "approve or reject.")
        approval["status"] = "approved"
        if approval["kind"] == "delete-jobs":
            count = len(state["jobs"])
            state["jobs"] = []
            verified = len(state["jobs"]) == 0
            return result("approval", "run the approved deletion and verify",
                          f"Approved and done. Deleted {count} job(s). "
                          "Verified: your pipeline is empty.", verified)
        if approval["kind"] == "clear-memory":
            state["preferences"] = {}
            verified = state["preferences"] == {}
            return result("approval", "run the approved clearing and verify",
                          "Approved and done. Memory cleared. Verified: "
                          "I remember nothing now.", verified)
        return result("approval", "approve the request",
                      f"Approval #{approval_id} approved.")

    match = re.match(r"remind me (.+?) to (.+)", text, re.I | re.S)
    if match:
        due = _parse_reminder_time(match.group(1), now)
        title = match.group(2).strip().rstrip(".")
        reminder = {"id": _next_id(state, "reminder"), "title": title,
                    "due": _iso(due), "done": False}
        state["reminders"].append(reminder)
        verified = any(r["id"] == reminder["id"]
                       for r in state["reminders"])
        return result("reminder", "store the reminder and verify",
                      f"Reminder #{reminder['id']} set: {title}, due "
                      f"{reminder['due'][:16].replace('T', ' ')}. "
                      "Verified in your reminders.", verified)

    if lowered in ("reminders", "my reminders", "list reminders"):
        open_reminders = [r for r in state["reminders"] if not r["done"]]
        if not open_reminders:
            return result("reminders", "read stored reminders",
                          "No open reminders.")
        lines = ["Reminders:"]
        lines.extend(f"  #{r['id']} {r['title']} (due "
                     f"{r['due'][:16].replace('T', ' ')})"
                     for r in open_reminders)
        return result("reminders", "read stored reminders",
                      "\n".join(lines))

    match = re.match(r"done reminder #?(\d+)", lowered)
    if match:
        reminder = next((r for r in state["reminders"]
                         if r["id"] == int(match.group(1))), None)
        if not reminder:
            return result("reminder", "find the reminder",
                          "I cannot find that reminder.", verified=False)
        reminder["done"] = True
        return result("reminder", "close the reminder and verify",
                      f"Reminder #{reminder['id']} done: "
                      f"{reminder['title']}.",
                      reminder["done"] is True)

    match = re.match(r"follow up:\s*(.+)", text, re.I | re.S)
    if match:
        item = {"id": _next_id(state, "followUp"),
                "title": match.group(1).strip().rstrip("."),
                "done": False, "createdAt": _iso(now)}
        state["followUps"].append(item)
        return result("follow-up", "store the follow up and verify",
                      f"Follow up #{item['id']} tracked: {item['title']}. "
                      "It stays open until you close it.",
                      any(f["id"] == item["id"] for f in state["followUps"]))

    if lowered in ("follow ups", "my follow ups", "open follow ups"):
        open_items = [f for f in state["followUps"] if not f["done"]]
        if not open_items:
            return result("follow-ups", "read stored follow ups",
                          "No open follow ups.")
        lines = ["Open follow ups:"]
        lines.extend(f"  #{f['id']} {f['title']}" for f in open_items)
        return result("follow-ups", "read stored follow ups",
                      "\n".join(lines))

    match = re.match(r"close follow up #?(\d+)", lowered)
    if match:
        item = next((f for f in state["followUps"]
                     if f["id"] == int(match.group(1))), None)
        if not item:
            return result("follow-up", "find the follow up",
                          "I cannot find that follow up.", verified=False)
        item["done"] = True
        return result("follow-up", "close only when you say resolved",
                      f"Follow up #{item['id']} closed: {item['title']}.",
                      item["done"] is True)

    if "voice" in lowered:
        return result("voice", "check voice availability",
                      "Voice input and output run where the platform "
                      "allows it, in the web app. On this desktop route "
                      "typed input is the fallback, and every command "
                      "works typed.")

    answer = gemini_text if gemini_text is not None else _gemini_answer(
        text, state["preferences"])
    if answer:
        return result("gemini", "ask Gemini with your preferences",
                      answer, verified=True, mode="live")
    return result(
        "demo", "no working Gemini key, stay in offline demo mode",
        "Offline demo mode: no working Gemini key is available, so I "
        "will not invent an answer to that. Every local job hunt tool "
        "still works. Try help, list jobs, briefing, or who should I "
        "follow up with. Set GEMINI_API_KEY for live answers.",
        verified=False, mode="demo")
