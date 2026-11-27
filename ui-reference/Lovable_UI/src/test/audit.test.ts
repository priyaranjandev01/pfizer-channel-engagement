import { describe, it, expect } from "vitest";
import { auditClaim, parseEmail } from "@/lib/audit";
import { inr } from "@/lib/format";

const base = { claimNo: "EXP-2026-0601", stockist: "Maa Tara Pharma", cfa: "Kolkata", batch: "K2300101", qty: 240, invoice: "INV/KOL/24/08840", claimDate: "2026-11-13" };

describe("audit rules", () => {
  it("approves a clean claim", () => expect(auditClaim(base).verdict).toBe("APPROVED"));
  it("rule 1: unknown batch rejected", () => expect(auditClaim({ ...base, batch: "K9999999" }).verdict).toBe("REJECTED"));
  it("rule 2: unexpired batch rejected", () => expect(auditClaim({ ...base, batch: "K2400059" }).rules[1]?.status).toBe("fail"));
  it("rule 3: >90 days after expiry rejected", () => expect(auditClaim({ ...base, claimDate: "2027-01-15" }).rules[2]?.status).toBe("fail"));
  it("rule 4: duplicate claim no rejected", () => expect(auditClaim({ ...base, claimNo: "EXP-2026-0412" }).rules[3]?.status).toBe("fail"));
  it("rule 5: missing invoice escalates", () => expect(auditClaim({ ...base, invoice: "" }).verdict).toBe("ESCALATE TO PERSON"));
  it("rule 6: qty above invoiced+free rejected", () => {
    expect(auditClaim({ ...base, qty: 1320 }).rules[5]?.status).toBe("pass");
    expect(auditClaim({ ...base, qty: 1321 }).rules[5]?.status).toBe("fail");
  });
  it("rule 7: values at PTS", () => expect(auditClaim(base).value).toBe(240 * 142.5));
  it("parses messy email", () => {
    const p = parseEmail("claim#EXP-2026-0601\nstockist: Maa Tara Pharma\nbatch no-K2300101   QTY:240\ninv INV/KOL/24/08840\nkolkata depot");
    expect(p).toMatchObject({ claimNo: "EXP-2026-0601", stockist: "Maa Tara Pharma", batch: "K2300101", qty: 240, invoice: "INV/KOL/24/08840", cfa: "Kolkata" });
  });
});

describe("₹ formatting", () => {
  it("crores", () => expect(inr(183800000)).toBe("₹18.38 Cr"));
  it("lakhs", () => expect(inr(7130000)).toBe("₹71.3 L"));
});
