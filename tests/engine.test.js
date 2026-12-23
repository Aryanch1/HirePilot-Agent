// HirePilot engine tests (mobile and web). Author: Aryanmouli Cherupalli.
const test = require('node:test');
const assert = require('node:assert');
const { blankState, handle, findSkills } = require('../lib/engine');

const NOW = new Date('2026-12-23T09:30:00');
function run(state, command, now) {
  return handle(state, command, { now: now || NOW });
}
function seeded() {
  const state = blankState();
  run(state, 'remember my skills are Java, Python, React, AWS, PostgreSQL');
  run(state, 'add job: Backend Engineer at Acme in Remote salary 110000');
  return state;
}

test('help lists commands', () => {
  assert.match(run(blankState(), 'help').reply, /add job/);
});
test('memory round trip', () => {
  const state = blankState();
  run(state, 'remember my target role is Backend Engineer');
  assert.match(run(state, 'what do you remember').reply, /Backend Engineer/);
});
test('add job parses fields', () => {
  const job = seeded().jobs[0];
  assert.strictEqual(job.company, 'Acme');
  assert.strictEqual(job.location, 'Remote');
  assert.strictEqual(job.salary, 110000);
});
test('duplicate job not added twice', () => {
  const state = seeded();
  assert.match(run(state, 'add job: Backend Engineer at Acme').reply, /Already tracked/);
  assert.strictEqual(state.jobs.length, 1);
});
test('mark status verifies', () => {
  const state = seeded();
  const result = run(state, 'mark Acme as applied');
  assert.strictEqual(result.verified, true);
  assert.strictEqual(state.jobs[0].status, 'applied');
});
test('attach jd scores match', () => {
  const state = seeded();
  const result = run(state, 'attach jd to Acme: We need Java, Spring Boot, PostgreSQL, Docker and Kubernetes.');
  assert.match(result.reply, /40%/);
  assert.strictEqual(state.jobs[0].matchScore, 40);
});
test('match without jd refuses to invent', () => {
  const result = run(seeded(), 'match Acme');
  assert.strictEqual(result.verified, false);
  assert.match(result.reply, /will not invent/);
});
test('findSkills dedupes contained skills', () => {
  const skills = findSkills('React Native and Spring Boot with Java');
  assert.ok(skills.includes('react native') && !skills.includes('react'));
});
test('tailor checklist and prep use stored jd', () => {
  const state = seeded();
  run(state, 'attach jd to Acme: Java, Docker and Kubernetes.');
  assert.match(run(state, 'tailor checklist for Acme').reply, /docker/);
  assert.match(run(state, 'prep interview for Acme').reply, /java/);
});
test('cover note is draft only', () => {
  assert.match(run(seeded(), 'draft cover note for Acme').reply, /never sends/);
});
test('follow up due after seven days', () => {
  const state = seeded();
  run(state, 'mark Acme as applied');
  assert.match(run(state, 'who should I follow up with').reply, /No application/);
  const later = new Date(NOW.getTime() + 8 * 86400000);
  assert.match(run(state, 'who should I follow up with', later).reply, /Acme/);
});
test('funnel stats and salary check', () => {
  const state = seeded();
  run(state, 'remember my salary range is 80000 to 130000');
  assert.match(run(state, 'check salary 110000').reply, /inside/);
  assert.match(run(state, 'funnel stats').reply, /saved: 1/);
});
test('delete all jobs needs approval', () => {
  const state = seeded();
  run(state, 'delete all jobs');
  assert.strictEqual(state.jobs.length, 1);
  run(state, 'approve 1');
  assert.strictEqual(state.jobs.length, 0);
});
test('approval expires after 48 hours', () => {
  const state = seeded();
  run(state, 'delete all jobs');
  const later = new Date(NOW.getTime() + 49 * 3600000);
  assert.strictEqual(run(state, 'approve 1', later).verified, false);
  assert.strictEqual(state.jobs.length, 1);
});
test('reminders and follow ups', () => {
  const state = blankState();
  run(state, 'remind me tomorrow at 9am to follow up with Acme');
  assert.match(run(state, 'reminders').reply, /Acme/);
  run(state, 'follow up: email the recruiter');
  assert.match(run(state, 'follow ups').reply, /recruiter/);
  run(state, 'close follow up 1');
  assert.match(run(state, 'follow ups').reply, /No open/);
});
test('briefing covers pipeline', () => {
  assert.match(run(seeded(), 'briefing').reply, /Daily job hunt briefing/);
});
test('offline demo mode honest', () => {
  const result = run(blankState(), 'what is the best company');
  assert.strictEqual(result.mode, 'demo');
  assert.match(result.reply, /Offline demo mode/);
});
test('gemini answer path live', () => {
  const result = handle(blankState(), 'tips', { now: NOW, geminiAnswer: 'Tailor it.' });
  assert.strictEqual(result.mode, 'live');
});
