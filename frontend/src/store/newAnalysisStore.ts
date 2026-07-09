import { create } from 'zustand';

interface NewAnalysisState {
  running: boolean;
  error: string | null;
  errorHints: string[];
  setRunning: (running: boolean) => void;
  setError: (error: string | null, hints?: string[]) => void;
}

export const useNewAnalysisStore = create<NewAnalysisState>((set) => ({
  running: false,
  error: null,
  errorHints: [],
  setRunning: (running) => set({ running }),
  setError: (error, hints = []) => set({ error, errorHints: hints }),
}));
