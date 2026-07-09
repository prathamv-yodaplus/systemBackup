export type AnalysisStatus = 'processing' | 'done' | 'failed';

export interface StartAnalysisResult {
  request_id: string;
  status: AnalysisStatus;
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

// GET /requests/{id}/analyses — the pipeline now runs as a background task, so
// `status` tells the caller whether to keep polling: while 'processing', the
// ocr_v3/ocr_v6/vision_llm slices are still empty placeholders, not errors.
export interface RequestAnalyses {
  request_id: string;
  status: AnalysisStatus;
  error_message: string | null;
  doc_type: string | null;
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
  status: AnalysisStatus;
  error_message: string | null;
  doc_type: string | null;
  confidence_v3: number | null;
  needs_llm_v3: boolean | null;
  confidence_v6: number | null;
  needs_llm_v6: boolean | null;
  has_vision_llm: boolean;
  updated_at: string | null;
}
