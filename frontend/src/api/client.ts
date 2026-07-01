const BASE = 'http://localhost:8000';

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

export interface UploadResult {
  request_id: string;
  doc_type: string;
  confidence: number;
  needs_llm: boolean;
  lines_detected: number;
  extracted_fields: Record<string, unknown>;
}

export interface FieldValidation {
  status: 'match' | 'partial' | 'mismatch' | 'not_found_in_ocr';
  score: number;
  ocr_value: string | null;
  user_value: string;
}

export interface ValidationResult {
  request_id: string;
  doc_type: string;
  overall_accuracy: number;
  overall_precision: number;
  fields: Record<string, FieldValidation>;
}

export const api = {
  createRequest: () =>
    request<{ request_id: string }>('/requests', { method: 'POST' }),

  uploadDocument: (requestId: string, docType: string, file: File) => {
    const form = new FormData();
    form.append('doc_type', docType);
    form.append('file', file);
    return request<UploadResult>(`/requests/${requestId}/upload`, {
      method: 'POST',
      body: form,
    });
  },

  validateFields: (requestId: string, fields: Record<string, string>) =>
    request<ValidationResult>(`/requests/${requestId}/validate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fields }),
    }),

  listRequests: () =>
    request<unknown[]>('/requests'),
};
