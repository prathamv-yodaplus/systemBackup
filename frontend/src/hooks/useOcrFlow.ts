import { useState } from 'react';
import * as requestsApi from '../service/requestsApi';
import { ApiError } from '../service/requestsApi';
import { useOcrFlowStore } from '../store/ocrFlowStore';
import { FIELD_CONFIG, type DocType } from '../theme/tokens';
import type { RequestAnalyses, UploadResult } from '../service/types';

const POLL_INTERVAL_MS = 3000;

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// GET /requests/{id}/analyses returns the full ocr_v3/ocr_v6/vision_llm breakdown,
// not the flat shape this page renders — adapt it, preferring whichever pipeline
// actually produced fields (v3 first, since that's the intended default pipeline,
// falling back to v6 then vision). lines_detected isn't part of this response at
// all (it never was — see the note in requestsApi.ts history), so it's always 0.
function toUploadResult(data: RequestAnalyses): UploadResult {
  const source = data.ocr_v3.extracted_fields && Object.keys(data.ocr_v3.extracted_fields).length > 0
    ? data.ocr_v3
    : data.ocr_v6.extracted_fields && Object.keys(data.ocr_v6.extracted_fields).length > 0
      ? data.ocr_v6
      : null;

  return {
    request_id: data.request_id,
    doc_type: data.doc_type ?? '',
    confidence: source?.confidence ?? 0,
    needs_llm: source?.needs_llm ?? false,
    lines_detected: 0,
    extracted_fields: source?.extracted_fields ?? data.vision_llm.fields ?? {},
  };
}

// Pure form-input state (doc type / file picked before submit, manual-entry
// field values) stays as local useState here — it never came from the API, so
// it doesn't belong in the zustand store. Everything server-derived (step,
// requestId, ocrResult, validation, error) lives in ocrFlowStore instead.
export function useOcrFlow() {
  const [docType, setDocType] = useState<DocType | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [userFields, setUserFields] = useState<Record<string, string>>({});

  const {
    step, requestId, ocrResult, validation, error, errorHints,
    setStep, setRequestId, setOcrResult, setValidation, setError, reset: resetStore,
  } = useOcrFlowStore();

  const setField = (key: string, value: string) =>
    setUserFields((prev) => ({ ...prev, [key]: value }));

  const canUpload = !!docType && !!file;
  const canValidate = docType
    ? FIELD_CONFIG[docType].every((f) => userFields[f.key]?.trim())
    : false;

  const handleUpload = async () => {
    if (!docType || !file) return;
    setError(null);
    setStep('processing');
    try {
      // startAnalysis creates the request and kicks off the background pipeline
      // in one call, returning almost immediately — this page can't move past
      // "processing" until fields actually exist, so it polls locally here.
      const { request_id } = await requestsApi.startAnalysis(docType, file);
      setRequestId(request_id);

      let data = await requestsApi.getRequestAnalyses(request_id);
      while (data.status === 'processing') {
        await sleep(POLL_INTERVAL_MS);
        data = await requestsApi.getRequestAnalyses(request_id);
      }

      if (data.status === 'failed') {
        setError(data.error_message ?? 'Pipeline failed');
        setStep('upload');
        return;
      }

      setOcrResult(toUploadResult(data));
      setStep('entry');
    } catch (e) {
      setError((e as Error).message, e instanceof ApiError ? e.hints : []);
      setStep('upload');
    }
  };

  const handleValidate = async () => {
    if (!requestId || !canValidate) return;
    setError(null);
    setStep('validating');
    try {
      const result = await requestsApi.validateFields(requestId, userFields);
      setValidation(result);
      setStep('results');
    } catch (e) {
      setError((e as Error).message, e instanceof ApiError ? e.hints : []);
      setStep('entry');
    }
  };

  const handleReset = () => {
    setDocType(null);
    setFile(null);
    setUserFields({});
    resetStore();
  };

  const backToUpload = () => {
    setStep('upload');
    setOcrResult(null);
  };

  return {
    step, docType, file, requestId, ocrResult, userFields, validation, error, errorHints,
    canUpload, canValidate,
    setDocType, setFile, setField, setStep,
    handleUpload, handleValidate, handleReset, backToUpload,
  };
}
