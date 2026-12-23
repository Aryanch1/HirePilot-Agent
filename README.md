# HirePilot Agent

A Jarvis like job hunt assistant that tracks your application pipeline, scores job descriptions against your real skills, builds tailoring checklists and interview prep from the description itself, and flags follow ups before they go stale, all from plain language commands. Built by Aryanmouli Cherupalli.

Tell HirePilot your skills once, add a job, paste the description, and it plans the step, uses a real local tool, verifies the result against stored state, and reports back in plain words. Nothing is invented: a match score only counts skills found in the description and in your remembered skills, missing skills are named honestly, and cover notes are drafts with brackets you fill with true facts. HirePilot never sends or submits anything for you.

Safety is part of the design. Deleting every tracked job or clearing your memory never happens on the first ask. It goes to an approval inbox with a risk label and a plain consequence line, and only an explicit approve carries it out. Stale requests expire after 48 hours.

## Who it helps

Job seekers who apply to many roles and lose track of where each one stands. HirePilot keeps saved, applied, interviewing, offer and rejected jobs in one pipeline, scores each description against your skills before you spend an hour tailoring, turns the description into a tailoring checklist and interview questions in its own words, reminds you to follow up after seven quiet days, and shows your funnel and interview rate in one morning briefing.

## How it works

1. Understand: the command is matched to one of the local job hunt tools, or treated as a general question.
2. Plan: every reply shows the plan line, for example "store the description and score it".
3. Use tools: pipeline, matching, tailoring, prep, cover drafts, follow up due, funnel stats, salary checks, memory, approvals, reminders and follow ups run locally with no network needed.
4. Verify: before anything counts as done, the result is checked against stored state, and the reply says so.
5. Report: plain words, honest limits. No description attached means no invented score, no skills remembered means HirePilot asks first, and an unknown question gets an honest offline answer instead of an invented one.

Gemini governs general questions when a key is present. With no key, or a key that does not work, HirePilot runs in clearly labelled offline demo mode and every local job hunt tool still works. The key lives only in the `GEMINI_API_KEY` environment variable on desktop, in device storage on mobile, or in the server environment for the web endpoint. It is never in code.

## Commands

| Say this | What happens |
| --- | --- |
| `remember my skills are Java, Python, React, AWS` | Stores your skills for matching |
| `remember my target role is Backend Engineer` | Stores your target role |
| `remember my salary range is 80000 to 130000` | Stores your range for salary checks |
| `add job: Backend Engineer at Acme in Remote salary 110000` | Tracks a job, duplicates refused |
| `list jobs` / `pipeline` / `jobs applied` | Pipeline grouped by status, or filtered |
| `mark Acme as applied` | Moves status: saved, applied, interviewing, offer, rejected |
| `job details Acme` | Stored facts about one job |
| `attach jd to Acme: <paste the description>` | Stores the description and scores the match |
| `match Acme` / `analyze jd: <paste it>` | Honest skill match score with matched and missing skills |
| `tailor checklist for Acme` | Resume tailoring steps from the description wording |
| `prep interview for Acme` | Interview questions built from description skills |
| `draft cover note for Acme` | Draft only, never sent, brackets for true facts |
| `who should I follow up with` | Applied or interviewing jobs quiet for 7 or more days |
| `funnel stats` | Counts per status and your interview rate |
| `check salary 110000` | Compares with your remembered range |
| `what do you remember` / `clear memory` | View memory, or clear it through the approval inbox |
| `delete all jobs` | Approval inbox first, nothing deleted on the first ask |
| `approvals` / `approve 1` / `reject 1` / `snooze approval 1` / `edit approval 1 keep Acme` | Approval inbox actions |
| `remind me tomorrow at 9am to follow up with Acme` | Reminders with `reminders` and `done reminder 1` |
| `follow up: email the recruiter` | Follow ups stay open until `close follow up 1` |
| `briefing` | Pipeline, follow ups due, reminders and approvals in one view |
| `help` | Every command with examples |

## Example session (real output)

From `examples/trial-session.txt`, a real 27 command run in offline demo mode:

```
you> add job: Backend Engineer at Acme in Remote salary 110000
Tracked and verified: Backend Engineer at Acme [saved] | Remote | salary 110000. 1 job(s) in your pipeline.

you> attach jd to Acme: We need Java, Spring Boot, PostgreSQL, Docker, Kubernetes and Kafka experience building REST microservices on AWS.
Description attached to Acme and verified.
Match for Backend Engineer at Acme: 56% (5 of 9 description skills are in your remembered skills).
Matched: java, spring boot, postgresql, aws, docker
Missing: kubernetes, rest, microservices, kafka

you> mark Acme as applied
Updated and verified: Backend Engineer at Acme [applied] | Remote | salary 110000 | match 56%. I will flag a follow up as due after 7 days with no change.

you> delete all jobs
Approval #1 created and waiting in your inbox. Risk: high. If approved, every tracked job and its description is deleted. This cannot be undone. Nothing has happened yet.
```

## Run it on desktop (Windows exe)

Download `HirePilot.exe` from the Releases page of this repo and double click it. No install needed. For live Gemini answers, set your free Gemini key as an environment variable before launching:

```
setx GEMINI_API_KEY "your key here"
```

Then close and reopen HirePilot. Without a key the app runs in clearly labelled offline demo mode and every local job hunt tool works.

## Run it from source (desktop)

Python 3.10 or newer, standard library only:

```
python desktop/cli.py "list jobs"
python desktop/cli.py
python desktop/app.py
```

State lives in `hirepilot-state.json` beside where you run the CLI, or set `HIREPILOT_STATE` to a path.

## Run it on mobile and web

Android: download `HirePilot.apk` from the Releases page of this repo and install it. The build is signed with a debug key, so Android may ask you to allow installing from your browser or files the first time.

From source, with Node 20 or newer:

```
npm install
npm run web
npm run android
```

On mobile, paste your free Gemini key in the app to enable live answers. The key stays in device storage only. Without it, offline demo mode is labelled plainly and every local job hunt tool works. Voice input and output run where the platform allows it, with typed fallback everywhere.

## Tests

```
python -m pytest tests/test_agent.py -q
npm test
npm run typecheck
npm run lint
```

34 Python tests and 18 JavaScript tests cover the pipeline, matching honesty, approvals and expiry, follow up due timing, funnel math, reminders, memory, and offline demo fallback with no key and with a fake key.

## Tech used

Python standard library for the desktop agent, Tkinter window and CLI. Expo and React Native with TypeScript for mobile and web, sharing one JavaScript engine. GitHub Actions builds the Windows exe with PyInstaller and the Android APK with Expo prebuild. Gemini governs general questions through an environment key only.

## License

MIT License. Copyright (c) 2026 Aryanmouli Cherupalli. See the LICENSE file.
