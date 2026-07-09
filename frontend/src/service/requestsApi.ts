import type {
  ValidationResult, RequestAnalyses, AnalysisSummary, StartAnalysisResult,
} from './types';

export const BASE = 'http://localhost:8000';

export class ApiError extends Error {
  hints: string[];
  constructor(message: string, hints: string[] = []) {
    super(message);
    this.hints = hints;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    if (detail && typeof detail === 'object') {
      throw new ApiError(detail.message ?? res.statusText, detail.errors ?? []);
    }
    throw new ApiError(
      typeof detail === 'string' ? detail : (body?.message ?? res.statusText),
    );
  }
  return res.json();
}

// Creates the request AND kicks off the pipeline as a background job in one
// call — returns immediately with status='processing', it does not wait for
// the pipeline to finish. Poll getRequestAnalyses to find out when it's done.
export const startAnalysis = (docType: string, file: File) => {
  const form = new FormData();
  form.append('doc_type', docType);
  form.append('file', file);
  return request<StartAnalysisResult>('/requests', {
    method: 'POST',
    body: form,
  });
};

export const validateFields = (requestId: string, fields: Record<string, string>) =>
  request<ValidationResult>(`/requests/${requestId}/validate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fields }),
  });

export const listAnalyses = () =>
  request<AnalysisSummary[]>('/analyses');

export const getRequestAnalyses = (requestId: string) =>
  request<RequestAnalyses>(`/requests/${requestId}/analyses`);
