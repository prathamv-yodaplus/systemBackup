import { create } from 'zustand';
import type { RequestAnalyses } from '../service/types';

interface AnalysisDetailState {
  data: RequestAnalyses | null;
  loading: boolean;
  error: string | null;
  setData: (data: RequestAnalyses | null) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
}

export const useAnalysisDetailStore = create<AnalysisDetailState>((set) => ({
  data: null,
  loading: true,
  error: null,
  setData: (data) => set({ data }),
  setLoading: (loading) => set({ loading }),
  setError: (error) => set({ error }),
}));
