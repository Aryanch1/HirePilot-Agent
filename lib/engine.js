// HirePilot Agent engine (mobile and web).
// Author: Aryanmouli Cherupalli. A Jarvis like job hunt assistant:
// plain language commands in, a clear plan, real local tools (job
// pipeline, description skill matching, tailoring checklists,
// interview prep, cover note drafts never sent, follow up due,
// funnel stats, salary checks, preference memory, approval inbox,
// reminders, follow ups, daily briefing), verified against stored
// state before anything counts as done. Gemini governs general
// questions when a key is present; otherwise clearly labelled
// offline demo mode. HirePilot never sends or submits anything.

const STATUSES = ['saved', 'applied', 'interviewing', 'offer', 'rejected'];
const STATUS_ALIASES = {
  saved: 'saved', save: 'saved', applied: 'applied', apply: 'applied',
  submitted: 'applied', interviewing: 'interviewing',
  interview: 'interviewing', offer: 'offer', offered: 'offer',
  rejected: 'rejected', rejection: 'rejected', closed: 'rejected',
};
const SKILL_DICTIONARY = [
  'java', 'python', 'javascript', 'typescript', 'react', 'angular', 'vue',
  'node.js', 'spring boot', 'django', 'flask', 'fastapi', 'express',
  'postgresql', 'postgres', 'mysql', 'mongodb', 'redis', 'dynamodb',
  'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'ci/cd',
  'jenkins', 'github actions', 'rest', 'graphql', 'microservices',
  'kafka', 'rabbitmq', 'sql', 'nosql', 'html', 'css', 'git', 'linux',
  'machine learning', 'deep learning', 'nlp', 'llm', 'rag', 'langchain',
  'pytorch', 'tensorflow', 'scikit-learn', 'pandas', 'numpy', 'spark',
  'hadoop', 'airflow', 'tableau', 'power bi', 'excel', 'agile', 'scrum',
  'unit testing', 'jest', 'pytest', 'selenium', 'cypress', 'kotlin',
  'swift', 'android', 'ios', 'flutter', 'react native', 'go', 'rust',
  'c++', 'c#', '.net', 'php', 'ruby', 'scala', 'elasticsearch',
  'system design', 'data structures', 'algorithms', 'oop', 'tdd',
  'oauth', 'jwt', 'websockets', 'grpc', 'firebase', 'supabase',
  'vector database', 'pinecone', 'prompt engineering', 'generative ai',
  'spring', 'hibernate', 'maven', 'gradle', 'webpack', 'tailwind',
  'next.js', 'redux', 'zustand', 'prisma', 'typeorm', 'sequelize',
];
const HELP_TEXT = [
  'HirePilot commands (plain words work):',
  '- add job: Backend Engineer at Acme in Remote salary 110000',
  '- list jobs | pipeline | jobs applied',
  '- mark Acme as applied | interviewing | offer | rejected | saved',
  '- job details Acme',
  '- remember my skills are Java, Python, React, AWS',
  '- remember my target role is Backend Engineer',
  '- remember my salary range is 80000 to 130000',
  '- attach jd to Acme: <paste the job description>',
  '- match Acme | analyze jd: <paste the job description>',
  '- tailor checklist for Acme',
  '- prep interview for Acme',
  '- draft cover note for Acme',
  '- who should I follow up with | funnel stats',
  '- check salary 120000',
  '- what do you remember | clear memory (needs approval)',
  '- delete all jobs (needs approval) | approvals | approve 1 | reject 1',
  '- remind me tomorrow at 9am to follow up with Acme',
  '- reminders | done reminder 1',
  '- follow up: email the Acme recruiter | follow ups | close follow up 1',
  '- briefing | help',
  'General questions go to Gemini when a key is present; without a ' +
    'working key HirePilot says plainly that it is in offline demo mode.',
  'HirePilot never sends or submits anything for you.',
].join('\n');

function blankState() {
  return {
    preferences: {}, jobs: [], reminders: [], followUps: [], approvals: [],
    counters: { job: 0, reminder: 0, followUp: 0, approval: 0 },
  };
}
function nextId(state, kind) { state.counters[kind] += 1; return state.counters[kind]; }
function skillsOf(state) {
  return (state.preferences.skills || '').split(',')
    .map((s) => s.trim().toLowerCase()).filter(Boolean);
}
function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
function findSkills(text) {
  const lowered = ` ${text.toLowerCase()} `;
  const found = SKILL_DICTIONARY.filter((skill) =>
    new RegExp(`(?<![a-z0-9])${escapeRe(skill)}(?![a-z0-9])`).test(lowered));
  return found.filter((s) => !found.some((o) => o !== s && o.includes(s)));
}
function matchReport(state, jdText, label) {
  const jdSkills = findSkills(jdText);
  const mine = skillsOf(state);
  if (!jdSkills.length) {
    return { score: null, text: 'I could not find recognised skills in that job description, so I will not invent a match score. Paste the full description and try again.' };
  }
  if (!mine.length) {
    return { score: null, text: `I do not know your skills yet, so I cannot score this honestly. First say: remember my skills are Java, Python, React. Skills I found in the description: ${jdSkills.join(', ')}.` };
  }
  const matched = jdSkills.filter((s) => mine.includes(s));
  const missing = jdSkills.filter((s) => !mine.includes(s));
  const score = Math.round((100 * matched.length) / jdSkills.length);
  const lines = [
    `Match for ${label}: ${score}% (${matched.length} of ${jdSkills.length} description skills are in your remembered skills).`,
    `Matched: ${matched.length ? matched.join(', ') : 'none'}`,
    `Missing: ${missing.length ? missing.join(', ') : 'none'}`,
  ];
  if (missing.length) {
    lines.push('Honest note: missing means not in your remembered skills. If you truly have one, add it to your skills; never claim a skill you do not have.');
  }
  return { score, text: lines.join('\n') };
}
function findJob(state, name) {
  const needle = name.trim().toLowerCase().replace(/\.$/, '');
  return state.jobs.find((j) => j.company.toLowerCase() === needle)
    || state.jobs.find((j) => needle
      && (j.company.toLowerCase().includes(needle)
        || j.role.toLowerCase().includes(needle)))
    || null;
}
function jobLine(job) {
  const bits = [`${job.role} at ${job.company} [${job.status}]`];
  if (job.location) bits.push(job.location);
  if (job.salary) bits.push(`salary ${job.salary}`);
  if (job.matchScore !== null && job.matchScore !== undefined) {
    bits.push(`match ${job.matchScore}%`);
  }
  return bits.join(' | ');
}
function followUpsDue(state, now) {
  const due = [];
  for (const job of state.jobs) {
    if (job.status === 'applied' || job.status === 'interviewing') {
      const since = new Date(job.statusSince || job.addedAt);
      const days = Math.floor((now - since) / 86400000);
      if (days >= 7) {
        due.push(`${job.role} at ${job.company} (${job.status} ${days} day(s) ago, a polite follow up is reasonable)`);
      }
    }
  }
  return due;
}
function briefing(state, now) {
  const lines = ['Daily job hunt briefing'];
  const counts = {};
  for (const s of STATUSES) counts[s] = state.jobs.filter((j) => j.status === s).length;
  lines.push(`Pipeline: ${STATUSES.map((s) => `${counts[s]} ${s}`).join(', ')}.`);
  const due = followUpsDue(state, now);
  if (due.length) {
    lines.push('Follow up due:');
    due.forEach((item) => lines.push(`  - ${item}`));
  } else {
    lines.push('No application follow ups are due right now.');
  }
  const openReminders = state.reminders.filter((r) => !r.done);
  if (openReminders.length) {
    lines.push('Reminders:');
    openReminders.forEach((r) => lines.push(`  - ${r.title} (due ${r.due.slice(0, 16).replace('T', ' ')})`));
  }
  const openFollow = state.followUps.filter((f) => !f.done);
  if (openFollow.length) {
    lines.push('Open follow ups:');
    openFollow.forEach((f) => lines.push(`  - ${f.title}`));
  }
  const pending = state.approvals.filter((a) => a.status === 'pending');
  if (pending.length) lines.push(`${pending.length} approval(s) waiting. Say approvals.`);
  if (state.preferences['target role']) {
    lines.push(`Target role: ${state.preferences['target role']}.`);
  }
  return lines.join('\n');
}
function parseReminderTime(text, now) {
  const lowered = text.toLowerCase();
  const dayOffset = lowered.includes('tomorrow') ? 1 : 0;
  let hour = 9; let minute = 0;
  const match = lowered.match(/(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/);
  if (match && (lowered.includes('am') || lowered.includes('pm') || lowered.includes(':'))) {
    hour = parseInt(match[1], 10);
    minute = parseInt(match[2] || '0', 10);
    if (match[3] === 'pm' && hour < 12) hour += 12;
    if (match[3] === 'am' && hour === 12) hour = 0;
  }
  const due = new Date(now);
  due.setDate(due.getDate() + dayOffset);
  due.setHours(hour, minute, 0, 0);
  if (dayOffset === 0 && due <= now) due.setDate(due.getDate() + 1);
  return due;
}
function addApproval(state, now, kind, title, risk, consequence) {
  const approval = {
    id: nextId(state, 'approval'), kind, title, risk, consequence,
    status: 'pending', createdAt: now.toISOString(), snoozedUntil: null,
  };
  state.approvals.push(approval);
  return approval;
}
function approvalReply(approval) {
  return `Approval #${approval.id} created and waiting in your inbox. Risk: ${approval.risk}. ${approval.consequence} Nothing has happened yet. Say approve ${approval.id}, reject ${approval.id}, or snooze approval ${approval.id}.`;
}

function handle(state, command, options) {
  const opts = options || {};
  const now = opts.now ? new Date(opts.now) : new Date();
  const text = (command || '').trim();
  const lowered = text.toLowerCase();
  for (const approval of state.approvals) {
    if (approval.status === 'pending'
      && now - new Date(approval.createdAt) > 48 * 3600000) {
      approval.status = 'expired';
    }
  }
  const result = (tool, plan, reply, verified = true, mode = 'demo') =>
    ({ state, tool, plan, reply, verified, mode });
  let match;

  if (!text || ['help', 'commands', 'what can you do'].includes(lowered)) {
    return result('help', 'show the command list', HELP_TEXT);
  }
  if (['briefing', 'daily briefing', 'morning briefing'].includes(lowered)) {
    return result('briefing', 'build the daily briefing from stored state', briefing(state, now));
  }
  match = text.match(/^remember (?:that )?(?:my )?(.+?) (?:is|are) (.+)$/is);
  if (match) {
    const keyName = match[1].trim().toLowerCase();
    const value = match[2].trim().replace(/\.$/, '');
    state.preferences[keyName] = value;
    return result('memory', `store preference '${keyName}' and verify`,
      `Remembered: your ${keyName} ${keyName.endsWith('s') ? 'are' : 'is'} ${value}. Verified in memory.`,
      state.preferences[keyName] === value);
  }
  if (['what do you remember', 'show memory', 'my preferences', 'memory'].includes(lowered)) {
    const keys = Object.keys(state.preferences).sort();
    if (!keys.length) {
      return result('memory', 'read stored preferences', 'I remember nothing yet. Try: remember my skills are Java, Python, React');
    }
    return result('memory', 'read stored preferences',
      ['What I remember:', ...keys.map((k) => `  - ${k}: ${state.preferences[k]}`)].join('\n'));
  }
  if (['clear memory', 'forget everything', 'forget memory'].includes(lowered)) {
    const approval = addApproval(state, now, 'clear-memory',
      'Clear all remembered preferences', 'medium',
      'If approved, every remembered preference is deleted. Jobs, reminders and follow ups stay.');
    return result('approval', 'gate memory clearing behind approval', approvalReply(approval));
  }
  match = text.match(/^(?:add|track|save) job:?\s+(.+)$/is);
  if (match) {
    let rest = match[1].trim();
    let salary = null;
    const salaryMatch = rest.match(/salary\s*\$?([\d,]+)/i);
    if (salaryMatch) {
      salary = parseInt(salaryMatch[1].replace(/,/g, ''), 10);
      rest = (rest.slice(0, salaryMatch.index)
        + rest.slice(salaryMatch.index + salaryMatch[0].length)).replace(/^[\s,]+|[\s,]+$/g, '');
    }
    let location = '';
    const locMatch = rest.match(/\bin\s+([A-Za-z][A-Za-z .]*)$/);
    if (locMatch && rest.slice(0, locMatch.index).includes(' at ')) {
      location = locMatch[1].trim();
      rest = rest.slice(0, locMatch.index).replace(/[\s,]+$/, '');
    }
    let role = rest; let company = '';
    const atMatch = rest.match(/^(.+?)\s+at\s+(.+)$/is);
    if (atMatch) {
      role = atMatch[1].trim();
      company = atMatch[2].trim().replace(/\.$/, '');
    }
    if (!company) {
      return result('add-job', 'parse role and company',
        'I need a company to track this honestly. Try: add job: Backend Engineer at Acme in Remote salary 110000', false);
    }
    const existing = findJob(state, company);
    if (existing && existing.role.toLowerCase() === role.toLowerCase()) {
      return result('add-job', 'check for a duplicate first',
        `Already tracked, so I did not duplicate it: ${jobLine(existing)}.`);
    }
    const job = {
      id: nextId(state, 'job'), role, company, location, salary,
      status: 'saved', jd: '', matchScore: null,
      addedAt: now.toISOString(), statusSince: now.toISOString(),
    };
    state.jobs.push(job);
    return result('add-job', 'store the job and verify it is tracked',
      `Tracked and verified: ${jobLine(job)}. ${state.jobs.length} job(s) in your pipeline.`,
      findJob(state, company) === job);
  }
  match = lowered.match(/^(?:list jobs|pipeline|my jobs|show jobs|jobs)(?:\s+(\w+))?$/);
  if (match) {
    const statusFilter = STATUS_ALIASES[match[1] || ''];
    const jobs = state.jobs.filter((j) => !statusFilter || j.status === statusFilter);
    if (!jobs.length) {
      return result('list-jobs', 'read the pipeline',
        `No jobs tracked${statusFilter ? ` with status ${statusFilter}` : ''} yet. Try: add job: Backend Engineer at Acme in Remote`);
    }
    const lines = [`Your pipeline (${jobs.length} job(s)):`];
    for (const status of STATUSES) {
      const group = jobs.filter((j) => j.status === status);
      if (group.length) {
        lines.push(`${status[0].toUpperCase()}${status.slice(1)}:`);
        group.forEach((j) => lines.push(`  - ${jobLine(j)}`));
      }
    }
    return result('list-jobs', 'read the pipeline', lines.join('\n'));
  }
  match = text.match(/^mark (.+?) as (\w+)$/i);
  if (match) {
    const job = findJob(state, match[1]);
    const status = STATUS_ALIASES[match[2].toLowerCase()];
    if (!job) {
      return result('mark', 'find the job first',
        `I cannot find a tracked job matching '${match[1]}'. Say list jobs.`, false);
    }
    if (!status) {
      return result('mark', 'validate the status',
        'Status must be one of: saved, applied, interviewing, offer, rejected.', false);
    }
    job.status = status;
    job.statusSince = now.toISOString();
    const extra = status === 'applied'
      ? ' I will flag a follow up as due after 7 days with no change.' : '';
    return result('mark', 'update the status and verify',
      `Updated and verified: ${jobLine(job)}.${extra}`,
      findJob(state, job.company).status === status);
  }
  match = text.match(/^(?:job details|details for|show job)\s+(.+)$/i);
  if (match) {
    const job = findJob(state, match[1]);
    if (!job) return result('details', 'find the job', 'I cannot find that job. Say list jobs.', false);
    return result('details', 'read the stored job', [
      jobLine(job),
      `Added: ${job.addedAt.slice(0, 10)}. Status since: ${job.statusSince.slice(0, 10)}.`,
      `Job description attached: ${job.jd ? 'yes' : `no. Say: attach jd to ${job.company}: <paste it>`}`,
    ].join('\n'));
  }
  match = text.match(/^attach jd to (.+?):\s*(.+)$/is);
  if (match) {
    const job = findJob(state, match[1]);
    if (!job) {
      return result('attach-jd', 'find the job',
        'I cannot find that job. Add it first, then attach the description.', false);
    }
    job.jd = match[2].trim();
    const report = matchReport(state, job.jd, `${job.role} at ${job.company}`);
    if (report.score !== null) job.matchScore = report.score;
    return result('attach-jd', 'store the description and score it',
      `Description attached to ${job.company} and verified.\n${report.text}`, Boolean(job.jd));
  }
  match = text.match(/^(?:match|score)\s+(.+)$/i);
  if (match && !lowered.startsWith('match jd')) {
    const job = findJob(state, match[1]);
    if (!job) return result('match', 'find the job', 'I cannot find that job. Say list jobs.', false);
    if (!job.jd) {
      return result('match', 'check for a stored description',
        `No job description is attached to ${job.company} yet, so I will not invent a score. Say: attach jd to ${job.company}: <paste it>`, false);
    }
    const report = matchReport(state, job.jd, `${job.role} at ${job.company}`);
    if (report.score !== null) job.matchScore = report.score;
    return result('match', 'score description skills against memory', report.text, report.score !== null);
  }
  match = text.match(/^(?:analyze|analyse) (?:jd|job description):?\s*(.+)$/is);
  if (match) {
    const report = matchReport(state, match[1], 'this job description');
    return result('match', 'score description skills against memory', report.text, report.score !== null);
  }
  match = text.match(/^(?:tailor checklist|tailoring checklist) for (.+)$/i);
  if (match) {
    const job = findJob(state, match[1]);
    if (!job) return result('tailor', 'find the job', 'I cannot find that job. Say list jobs.', false);
    if (!job.jd) {
      return result('tailor', 'check for a stored description',
        `Attach the description first so the checklist is honest: attach jd to ${job.company}: <paste it>`, false);
    }
    const jdSkills = findSkills(job.jd);
    const mine = skillsOf(state);
    const matched = jdSkills.filter((s) => mine.includes(s));
    const missing = jdSkills.filter((s) => !mine.includes(s));
    const lines = [
      `Tailoring checklist for ${job.role} at ${job.company}:`,
      `Put these matched skills where a reader sees them first: ${matched.length ? matched.join(', ') : 'none matched yet'}`,
      'Mirror the description wording for those skills in your summary and bullets, with real metrics only. Never invent a number.',
    ];
    if (missing.length) {
      lines.push(`Missing from your remembered skills: ${missing.join(', ')}. Add one only if you truly have it; otherwise be ready to talk about learning it.`);
    }
    lines.push('Name the exact role and company in your summary.');
    lines.push('Check the tailored file name before you apply, and keep this version for this job only.');
    return result('tailor', 'build the checklist from stored skills', lines.join('\n'));
  }
  match = text.match(/^(?:prep interview|interview prep|prepare interview) for (.+)$/i);
  if (match) {
    const job = findJob(state, match[1]);
    if (!job) return result('prep', 'find the job', 'I cannot find that job. Say list jobs.', false);
    const skills = job.jd ? findSkills(job.jd) : [];
    const lines = [
      `Interview prep for ${job.role} at ${job.company}:`,
      '1. Tell me about yourself, aimed at this role.',
      '2. Why this company, in one honest sentence each for the product, the team and the work.',
    ];
    skills.slice(0, 4).forEach((skill, index) => {
      lines.push(`${index + 3}. A real project where you used ${skill}: the problem, your part, the result.`);
    });
    lines.push('Prepare two questions of your own about the team, the roadmap and how success is measured.');
    if (!skills.length) {
      lines.push('Attach the job description and I will add skill questions from its own words.');
    }
    return result('prep', 'build prep from the stored description', lines.join('\n'));
  }
  match = text.match(/^(?:draft cover note|cover note|draft cover letter) for (.+)$/i);
  if (match) {
    const job = findJob(state, match[1]);
    if (!job) return result('cover', 'find the job', 'I cannot find that job. Say list jobs.', false);
    const name = state.preferences.name || '[your name]';
    const skills = job.jd ? findSkills(job.jd) : skillsOf(state);
    const mine = skillsOf(state);
    const matched = skills.filter((s) => mine.includes(s)).slice(0, 4);
    const useSkills = matched.length ? matched : mine.slice(0, 4);
    return result('cover', 'draft from stored job and skills', [
      `Draft cover note for ${job.role} at ${job.company} (draft only, HirePilot never sends anything):`,
      '',
      `Hello ${job.company} team,`,
      '',
      `I am applying for the ${job.role} role. My strongest match for your description is ${useSkills.length ? useSkills.join(', ') : '[your matched skills]'}, and I would bring [one real result with a real number] to your team.`,
      '',
      'I would welcome a short call to talk about the role.',
      '',
      `Thank you for your time,\n${name}`,
      '',
      'Fill every bracket with something true before you use it.',
    ].join('\n'));
  }
  if (['who should i follow up with', 'follow up due', 'follow ups due', 'who do i follow up with'].includes(lowered)) {
    const due = followUpsDue(state, now);
    if (!due.length) {
      return result('follow-due', 'check application ages',
        'No application follow ups are due. I flag applied or interviewing jobs after 7 days with no status change.');
    }
    return result('follow-due', 'check application ages',
      ['Follow up due:', ...due.map((item) => `  - ${item}`)].join('\n'));
  }
  if (['funnel stats', 'stats', 'my stats', 'funnel'].includes(lowered)) {
    const counts = {};
    for (const s of STATUSES) counts[s] = state.jobs.filter((j) => j.status === s).length;
    const lines = [`Funnel stats (${state.jobs.length} job(s) tracked):`,
      ...STATUSES.map((s) => `  - ${s}: ${counts[s]}`)];
    const appliedEver = counts.applied + counts.interviewing + counts.offer + counts.rejected;
    if (appliedEver) {
      const rate = Math.round((100 * (counts.interviewing + counts.offer)) / appliedEver);
      lines.push(`Interview rate so far: ${rate}% of jobs that left the saved stage.`);
    } else {
      lines.push('No applications yet, so no interview rate to report honestly.');
    }
    return result('stats', 'count the stored pipeline', lines.join('\n'));
  }
  match = lowered.match(/^check salary \$?([\d,]+)/);
  if (match) {
    const amount = parseInt(match[1].replace(/,/g, ''), 10);
    const numbers = (state.preferences['salary range'] || '')
      .match(/[\d,]+/g)?.map((n) => parseInt(n.replace(/,/g, ''), 10)) || [];
    if (numbers.length < 2) {
      return result('salary', 'read the remembered range',
        'I do not know your salary range yet. Say: remember my salary range is 80000 to 130000', false);
    }
    const low = Math.min(...numbers); const high = Math.max(...numbers);
    const verdict = amount < low ? `below your range (${low} to ${high})`
      : amount > high ? `above your range (${low} to ${high})`
        : `inside your range (${low} to ${high})`;
    return result('salary', 'compare with the remembered range', `${amount} is ${verdict}.`);
  }
  if (['delete all jobs', 'clear jobs', 'remove all jobs'].includes(lowered)) {
    const approval = addApproval(state, now, 'delete-jobs',
      `Delete all ${state.jobs.length} tracked job(s)`, 'high',
      'If approved, every tracked job and its description is deleted. This cannot be undone.');
    return result('approval', 'gate job deletion behind approval', approvalReply(approval));
  }
  if (['approvals', 'approval inbox', 'pending approvals'].includes(lowered)) {
    const pending = state.approvals.filter((a) => a.status === 'pending');
    if (!pending.length) return result('approvals', 'read the approval inbox', 'Your approval inbox is empty.');
    return result('approvals', 'read the approval inbox',
      ['Approval inbox:', ...pending.map((a) => `  #${a.id} [${a.risk} risk] ${a.title}. ${a.consequence}`)].join('\n'));
  }
  match = lowered.match(/^(approve|reject|snooze approval|edit approval) #?(\d+)(?:\s+(.+))?$/);
  if (match) {
    const action = match[1];
    const approvalId = parseInt(match[2], 10);
    const approval = state.approvals.find((a) => a.id === approvalId);
    if (!approval || approval.status !== 'pending') {
      return result('approval', 'find a pending approval',
        `No pending approval #${approvalId}. Say approvals.`, false);
    }
    if (action === 'reject') {
      approval.status = 'rejected';
      return result('approval', 'reject and verify nothing ran',
        `Approval #${approvalId} rejected. Nothing was changed.`);
    }
    if (action === 'snooze approval') {
      approval.snoozedUntil = new Date(now.getTime() + 24 * 3600000).toISOString();
      return result('approval', 'snooze for 24 hours',
        `Approval #${approvalId} snoozed for 24 hours. It still expires 48 hours after it was created.`);
    }
    if (action === 'edit approval') {
      const note = (match[3] || '').trim();
      if (!note) {
        return result('approval', 'read the edit note',
          `Say what to change, for example: edit approval ${approvalId} keep the Acme job`, false);
      }
      approval.title += ` (edited: ${note})`;
      return result('approval', 'record the edit on the request',
        `Approval #${approvalId} edited: ${approval.title}. It still needs your approve or reject.`);
    }
    approval.status = 'approved';
    if (approval.kind === 'delete-jobs') {
      const count = state.jobs.length;
      state.jobs = [];
      return result('approval', 'run the approved deletion and verify',
        `Approved and done. Deleted ${count} job(s). Verified: your pipeline is empty.`,
        state.jobs.length === 0);
    }
    if (approval.kind === 'clear-memory') {
      state.preferences = {};
      return result('approval', 'run the approved clearing and verify',
        'Approved and done. Memory cleared. Verified: I remember nothing now.',
        Object.keys(state.preferences).length === 0);
    }
    return result('approval', 'approve the request', `Approval #${approvalId} approved.`);
  }
  match = text.match(/^remind me (.+?) to (.+)$/is);
  if (match) {
    const due = parseReminderTime(match[1], now);
    const title = match[2].trim().replace(/\.$/, '');
    const reminder = {
      id: nextId(state, 'reminder'), title, due: due.toISOString(), done: false,
    };
    state.reminders.push(reminder);
    return result('reminder', 'store the reminder and verify',
      `Reminder #${reminder.id} set: ${title}, due ${reminder.due.slice(0, 16).replace('T', ' ')}. Verified in your reminders.`,
      state.reminders.some((r) => r.id === reminder.id));
  }
  if (['reminders', 'my reminders', 'list reminders'].includes(lowered)) {
    const open = state.reminders.filter((r) => !r.done);
    if (!open.length) return result('reminders', 'read stored reminders', 'No open reminders.');
    return result('reminders', 'read stored reminders',
      ['Reminders:', ...open.map((r) => `  #${r.id} ${r.title} (due ${r.due.slice(0, 16).replace('T', ' ')})`)].join('\n'));
  }
  match = lowered.match(/^done reminder #?(\d+)$/);
  if (match) {
    const reminder = state.reminders.find((r) => r.id === parseInt(match[1], 10));
    if (!reminder) return result('reminder', 'find the reminder', 'I cannot find that reminder.', false);
    reminder.done = true;
    return result('reminder', 'close the reminder and verify',
      `Reminder #${reminder.id} done: ${reminder.title}.`, reminder.done === true);
  }
  match = text.match(/^follow up:\s*(.+)$/is);
  if (match) {
    const item = {
      id: nextId(state, 'followUp'),
      title: match[1].trim().replace(/\.$/, ''),
      done: false, createdAt: now.toISOString(),
    };
    state.followUps.push(item);
    return result('follow-up', 'store the follow up and verify',
      `Follow up #${item.id} tracked: ${item.title}. It stays open until you close it.`,
      state.followUps.some((f) => f.id === item.id));
  }
  if (['follow ups', 'my follow ups', 'open follow ups'].includes(lowered)) {
    const open = state.followUps.filter((f) => !f.done);
    if (!open.length) return result('follow-ups', 'read stored follow ups', 'No open follow ups.');
    return result('follow-ups', 'read stored follow ups',
      ['Open follow ups:', ...open.map((f) => `  #${f.id} ${f.title}`)].join('\n'));
  }
  match = lowered.match(/^close follow up #?(\d+)$/);
  if (match) {
    const item = state.followUps.find((f) => f.id === parseInt(match[1], 10));
    if (!item) return result('follow-up', 'find the follow up', 'I cannot find that follow up.', false);
    item.done = true;
    return result('follow-up', 'close only when you say resolved',
      `Follow up #${item.id} closed: ${item.title}.`, item.done === true);
  }
  if (lowered.includes('voice')) {
    return result('voice', 'check voice availability',
      'Voice input and output run where the platform allows it, in the web app. Typed input is the fallback, and every command works typed.');
  }
  if (opts.geminiAnswer) {
    return result('gemini', 'ask Gemini with your preferences', opts.geminiAnswer, true, 'live');
  }
  return result('demo', 'no working Gemini key, stay in offline demo mode',
    'Offline demo mode: no working Gemini key is available, so I will not invent an answer to that. Every local job hunt tool still works. Try help, list jobs, briefing, or who should I follow up with. Add your free Gemini key for live answers.',
    false, 'demo');
}

module.exports = { blankState, handle, briefing, findSkills, followUpsDue };
