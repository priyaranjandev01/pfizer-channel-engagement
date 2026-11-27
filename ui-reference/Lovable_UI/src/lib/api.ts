import { auditClaim, type AuditResult, type ClaimInput } from "./audit";
import { answerLocally, type AskAnswer } from "./ask";

export const API_BASE = (import.meta.env["VITE_API_BASE_URL"] as string | undefined)?.replace(/\/$/, "") || "";
export const isLive = !!API_BASE;

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`API ${r.status}`);
  return r.json() as Promise<T>;
}

export async function runAudit(c: ClaimInput): Promise<AuditResult> {
  if (isLive) { try { return await post<AuditResult>("/api/audit", c); } catch { /* fall back */ } }
  return auditClaim(c);
}

export async function ask(question: string): Promise<AskAnswer> {
  if (isLive) { try { return await post<AskAnswer>("/api/ask", { question }); } catch { /* fall back */ } }
  await new Promise((r) => setTimeout(r, 700));
  return answerLocally(question);
}
