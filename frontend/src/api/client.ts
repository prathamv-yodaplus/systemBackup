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

export interface RequestRecord {
  id: string;
  created_at: string;
}

// One pipeline's slice of a request's analysis — shared shape for ocr_v3 / ocr_v6.
export interface OcrPipelineAnalysis {
  ocr_text: string | null;
  extracted_fields: Record<string, unknown> | null;
  confidence: number | null;
  needs_llm: boolean | null;
  images: string[];
}

// v6 (PP-StructureV3) additionally detects tables — v3 (plain OCR) never does.
export interface OcrV6PipelineAnalysis extends OcrPipelineAnalysis {
  tables: string[];
}

// The vision LLM pipeline returns only the JSON the model produced — no OCR steps,
// so no images. Shape is model-defined; these three keys are the ones the current
// vision prompt asks for (see backend/src/params/vision_prompt.yaml).
export interface VisionLlmAnalysis {
  detected_doc_type?: string;
  hint_doc_type?: string;
  hint_confidence?: number;
  fields?: Record<string, unknown>;
  [key: string]: unknown;
}

// Response shape shared by POST /requests/{id}/result-analyses and
// GET /requests/{id}/analyses — running all 3 pipelines and re-reading the
// stored result return the exact same shape.
export interface RequestAnalyses {
  request_id: string;
  doc_type: string;
  updated_at: string | null;
  ocr_v3: OcrPipelineAnalysis;
  ocr_v6: OcrV6PipelineAnalysis;
  vision_llm: VisionLlmAnalysis;
}

// One row per request in the GET /analyses history list — headline numbers only,
// fetch RequestAnalyses for the full breakdown (fields + images + tables).
export interface AnalysisSummary {
  request_id: string;
  created_at: string;
  doc_type: string | null;
  confidence_v3: number | null;
  needs_llm_v3: boolean | null;
  confidence_v6: number | null;
  needs_llm_v6: boolean | null;
  has_vision_llm: boolean;
  updated_at: string | null;
}

export const api = {
  createRequest: () =>
    request<{ request_id: string }>('/requests', { method: 'POST' }),

  uploadDocument: (requestId: string, docType: string, file: File) => {
    const form = new FormData();
    form.append('doc_type', docType);
    form.append('file', file);
    return request<UploadResult>(`/requests/${requestId}/result-analyses`, {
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
    request<RequestRecord[]>('/requests'),

  // Testing endpoint — runs v3 (PaddleOCR), v6 (PP-StructureV3), and the vision
  // LLM on the same upload in parallel, for comparing all 3 pipelines at once.
  runAllPipelines: (requestId: string, docType: string, file: File) => {
    const form = new FormData();
    form.append('doc_type', docType);
    form.append('file', file);
    return request<RequestAnalyses>(`/requests/${requestId}/result-analyses`, {
      method: 'POST',
      body: form,
    });
  },

  listAnalyses: () =>
    request<AnalysisSummary[]>('/analyses'),

  getRequestAnalyses: (requestId: string) =>
    request<RequestAnalyses>(`/requests/${requestId}/analyses`),
};
