import { useCallback, useEffect, useState } from "react";

export type DemoStage =
  | "idle"
  | "meera_loading"
  | "meera_card"
  | "meera_rescue_open"
  | "meera_rescue_approved"
  | "suresh_loading"
  | "suresh_card"
  | "suresh_fraud_revealed"
  | "done";

export interface DemoState {
  active: boolean;
  stage: DemoStage;
  start: () => void;
  stop: () => void;
  advance: () => void;
}

const STAGE_ORDER: DemoStage[] = [
  "meera_loading",
  "meera_card",
  "meera_rescue_open",
  "meera_rescue_approved",
  "suresh_loading",
  "suresh_card",
  "suresh_fraud_revealed",
  "done",
];

export function useDemoMode(): DemoState {
  const [active, setActive] = useState(false);
  const [stage, setStage] = useState<DemoStage>("idle");

  useEffect(() => {
    const search = new URLSearchParams(window.location.search);
    if (search.get("demo") === "1") {
      setActive(true);
      setStage("meera_loading");
    }
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.key === "d" || e.key === "D") && !e.metaKey && !e.ctrlKey) {
        const target = e.target as HTMLElement;
        if (target && ["INPUT", "TEXTAREA"].includes(target.tagName)) return;
        setActive((v) => !v);
        setStage((s) => (s === "idle" ? "meera_loading" : "idle"));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const advance = useCallback(() => {
    setStage((s) => {
      const idx = STAGE_ORDER.indexOf(s);
      if (idx < 0) return STAGE_ORDER[0];
      return STAGE_ORDER[Math.min(idx + 1, STAGE_ORDER.length - 1)];
    });
  }, []);

  const start = useCallback(() => {
    setActive(true);
    setStage("meera_loading");
  }, []);

  const stop = useCallback(() => {
    setActive(false);
    setStage("idle");
  }, []);

  return { active, stage, start, stop, advance };
}
