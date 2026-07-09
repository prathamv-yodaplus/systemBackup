import { create } from 'zustand';
import * as requestsApi from '../service/requestsApi';
import type { AnalysisSummary } from '../service/types';

interface AnalysesListState {
  rows: AnalysisSummary[];
  loading: boolean;
  error: string | null;
  // refresh lives on the store (not just the hook) so it can be triggered from
  // anywhere — e.g. the global in-flight poller, which runs even when
  // AnalysesListPage isn't mounted to consume it.
  refresh: () => Promise<void>;
}

export const useAnalysesListStore = create<AnalysesListState>((set) => ({
  rows: [],
  loading: true,
  error: null,
  refresh: async () => {
    set({ loading: true });
    try {
      const data = await requestsApi.listAnalyses();
      set({ rows: data });
    } catch (e) {
      set({ error: (e as Error).message });
    } finally {
      set({ loading: false });
    }
  },
}));
