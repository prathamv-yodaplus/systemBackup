import { create } from 'zustand';
import type { AnalysisStatus } from '../service/types';

interface InFlightEntry {
  status: AnalysisStatus;
  docType: string;
}

interface InFlightAnalysesState {
  entries: Record<string, InFlightEntry>;
  add: (requestId: string, docType: string) => void;
  updateStatus: (requestId: string, status: AnalysisStatus) => void;
  remove: (requestId: string) => void;
}

// A plain zustand store is a module-level singleton, so this survives page
// navigation with no extra work — it's what lets a background analysis stay
// tracked even after the user leaves the page that kicked it off.
export const useInFlightAnalysesStore = create<InFlightAnalysesState>((set) => ({
  entries: {},
  add: (requestId, docType) =>
    set((state) => ({ entries: { ...state.entries, [requestId]: { status: 'processing', docType } } })),
  updateStatus: (requestId, status) =>
    set((state) => {
      if (!state.entries[requestId]) return state;
      return { entries: { ...state.entries, [requestId]: { ...state.entries[requestId], status } } };
    }),
  remove: (requestId) =>
    set((state) => {
      const { [requestId]: _removed, ...rest } = state.entries;
      return { entries: rest };
    }),
}));
