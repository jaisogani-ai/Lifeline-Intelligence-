import { useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  BuyerGraphResult,
  ExplanationResult,
  FraudResult,
  HealthCard,
  PortfolioRow,
  RescueResult,
} from "../api/types";

export interface MsmeBundle {
  loading: boolean;
  error: string | null;
  healthcard?: HealthCard;
  fraud?: FraudResult;
  buyers?: BuyerGraphResult;
  rescue?: RescueResult;
  explanation?: ExplanationResult;
}

export function useMsmeList() {
  const [rows, setRows] = useState<PortfolioRow[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    setLoading(true);
    try {
      const data = await api.listMsmes();
      setRows(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  return { rows, loading, refresh };
}

export function useMsmeBundle(id: number | null, slug: string | null): MsmeBundle & { reload: () => void } {
  const [state, setState] = useState<MsmeBundle>({ loading: false, error: null });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let cancelled = false;
    if (id == null || slug == null) return;
    setState((s) => ({ ...s, loading: true, error: null }));
    Promise.all([
      api.healthcard(id, slug),
      api.fraud(id, slug),
      api.buyers(id, slug),
      api.rescue(id, slug),
      api.explanation(id, slug),
    ])
      .then(([healthcard, fraud, buyers, rescue, explanation]) => {
        if (cancelled) return;
        setState({ loading: false, error: null, healthcard, fraud, buyers, rescue, explanation });
      })
      .catch((err) => {
        if (cancelled) return;
        setState((s) => ({ ...s, loading: false, error: String(err) }));
      });
    return () => {
      cancelled = true;
    };
  }, [id, slug, nonce]);

  return { ...state, reload: () => setNonce((n) => n + 1) };
}
