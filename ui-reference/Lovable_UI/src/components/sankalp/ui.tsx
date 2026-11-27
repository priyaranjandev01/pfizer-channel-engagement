import { motion, useMotionValue, animate } from "framer-motion";
import { useEffect, useState, type ReactNode } from "react";
import { FileText } from "lucide-react";
import { cn } from "@/lib/utils";

export function PageHeader({ eyebrow, title, children }: { eyebrow: string; title: string; children?: ReactNode }) {
  return (
    <motion.header initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }} className="mb-8">
      <p className="text-xs font-semibold uppercase tracking-[0.25em] text-escalate">{eyebrow}</p>
      <h1 className="mt-2 text-4xl font-semibold text-foreground md:text-5xl">{title}</h1>
      {children && <div className="mt-3 max-w-3xl text-muted-foreground">{children}</div>}
      <div className="mt-6 h-px w-full shimmer-line" />
    </motion.header>
  );
}

export function Source({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded border border-border bg-secondary/60 px-1.5 py-0.5 font-mono text-[10.5px] text-muted-foreground", className)}>
      <FileText className="h-3 w-3" />{children}
    </span>
  );
}

export function Panel({ children, className, delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay }}
      className={cn("rounded-2xl border border-border bg-card p-6 shadow-[0_1px_0_var(--border),0_18px_40px_-28px_color-mix(in_oklab,var(--ink)_45%,transparent)]", className)}
    >
      {children}
    </motion.section>
  );
}

export function CountUp({ to, format }: { to: number; format: (n: number) => string }) {
  const mv = useMotionValue(0);
  const [v, setV] = useState(format(0));
  useEffect(() => {
    const c = animate(mv, to, { duration: 1.6, ease: [0.16, 1, 0.3, 1], onUpdate: (x) => setV(format(x)) });
    return () => c.stop();
  }, [to]);
  return <span className="tabular">{v}</span>;
}

export const toneText = { approve: "text-approve", escalate: "text-escalate", reject: "text-reject", ink: "text-ink" } as const;
export const toneBg = { approve: "bg-approve", escalate: "bg-escalate", reject: "bg-reject", ink: "bg-ink" } as const;
