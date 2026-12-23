export interface HireApproval {
  id: number;
  kind: string;
  title: string;
  risk: string;
  consequence: string;
  status: string;
  createdAt: string;
  snoozedUntil: string | null;
}
export interface HireJob {
  id: number;
  role: string;
  company: string;
  location: string;
  salary: number | null;
  status: string;
  jd: string;
  matchScore: number | null;
  addedAt: string;
  statusSince: string;
}
export interface HireReminder {
  id: number;
  title: string;
  due: string;
  done: boolean;
}
export interface HireFollowUp {
  id: number;
  title: string;
  done: boolean;
  createdAt: string;
}
export interface HireState {
  preferences: Record<string, string>;
  jobs: HireJob[];
  reminders: HireReminder[];
  followUps: HireFollowUp[];
  approvals: HireApproval[];
  counters: { job: number; reminder: number; followUp: number; approval: number };
}
export interface HireResult {
  state: HireState;
  tool: string;
  plan: string;
  reply: string;
  verified: boolean;
  mode: string;
}
export function blankState(): HireState;
export function handle(
  state: HireState,
  command: string,
  options?: { now?: Date | string; geminiAnswer?: string; mode?: string }
): HireResult;
export function briefing(state: HireState, now: Date): string;
export function findSkills(text: string): string[];
export function followUpsDue(state: HireState, now: Date): string[];
