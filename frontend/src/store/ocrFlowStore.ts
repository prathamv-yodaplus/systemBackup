import { create } from 'zustand';
import type { UploadResult, ValidationResult } from '../service/types';

export type OcrStep = 'select' | 'upload' | 'processing' | 'entry' | 'validating' | 'results';

interface OcrFlowState {
  step: OcrStep;
  requestId: string | null;
  ocrResult: UploadResult | null;
  validation: ValidationResult | null;
  error: string | null;
  errorHints: string[];
  setStep: (step: OcrStep) => void;
  setRequestId: (requestId: string | null) => void;
  setOcrResult: (ocrResult: UploadResult | null) => void;
  setValidation: (validation: ValidationResult | null) => void;
  setError: (error: string | null, hints?: string[]) => void;
  reset: () => void;
}

const initialState = {
  step: 'select' as OcrStep,
  requestId: null,
  ocrResult: null,
  validation: null,
  error: null,
  errorHints: [] as string[],
};

export const useOcrFlowStore = create<OcrFlowState>((set) => ({
  ...initialState,
  setStep: (step) => set({ step }),
  setRequestId: (requestId) => set({ requestId }),
  setOcrResult: (ocrResult) => set({ ocrResult }),
  setValidation: (validation) => set({ validation }),
  setError: (error, hints = []) => set({ error, errorHints: hints }),
  reset: () => set(initialState),
}));
