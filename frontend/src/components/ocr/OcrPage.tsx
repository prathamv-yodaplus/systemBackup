import React from 'react';
import { useOcrFlow } from '../../hooks/useOcrFlow';
import { type OcrStep } from '../../store/ocrFlowStore';
import { FIELD_CONFIG } from '../../theme/tokens';
import Card from '../ui/Card';
import Button from '../ui/Button';
import InfoBox from '../ui/InfoBox';
import Spinner from '../ui/Spinner';
import DocTypeSelector from './DocTypeSelector';
import UploadZone from './UploadZone';
import ManualEntryForm from './ManualEntryForm';
import ComparisonTable from './ComparisonTable';
import ExtractedFieldsPanel from './ExtractedFieldsPanel';

const STEP_LABELS: Record<OcrStep, string> = {
  select:     '1. Select Document Type',
  upload:     '2. Upload Document',
  processing: '2. Running OCR…',
  entry:      '3. Enter Details Manually',
  validating: '3. Validating…',
  results:    '4. Results',
};

const OcrPage: React.FC = () => {
  const {
    step, docType, file, ocrResult, userFields, validation, error, errorHints,
    canUpload, canValidate,
    setDocType, setFile, setField, setStep,
    handleUpload, handleValidate, handleReset, backToUpload,
  } = useOcrFlow();

  return (
    <div className="max-w-2xl mx-auto px-4 py-10">
      <div className="mb-6">
        <h1 className="text-2xl font-extrabold text-brand-text tracking-tight">OCR & Validation</h1>
        <p className="text-sm text-brand-muted mt-1">Upload a document · Extract fields · Validate against your input</p>
      </div>

      <div className="flex items-center gap-2 mb-5 text-xs font-semibold text-brand-muted">
        {(['select', 'upload', 'entry', 'results'] as const).map((s, i) => {
          const stepOrder: OcrStep[] = ['select', 'upload', 'processing', 'entry', 'validating', 'results'];
          const currentIdx = stepOrder.indexOf(step);
          const sIdx = stepOrder.indexOf(s);
          const done   = sIdx < currentIdx;
          const active = s === step || (step === 'processing' && s === 'upload') || (step === 'validating' && s === 'entry');
          return (
            <React.Fragment key={s}>
              <span className={`${active ? 'text-brand-green font-bold' : done ? 'text-brand-green' : ''}`}>
                {done ? '✓ ' : ''}{STEP_LABELS[s]}
              </span>
              {i < 3 && <span className="text-brand-border">›</span>}
            </React.Fragment>
          );
        })}
      </div>

      {error && (
        <InfoBox variant="red">
          <div>
            <p className="font-semibold">{error}</p>
            {errorHints.length > 0 && (
              <ul className="mt-1.5 space-y-0.5">
                {errorHints.map((hint, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <span className="shrink-0">•</span>
                    <span>{hint}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </InfoBox>
      )}

      {step === 'select' && (
        <Card title="Select Document Type" subtitle="Choose the type of document you want to verify.">
          <DocTypeSelector value={docType} onChange={setDocType} />
          <div className="flex justify-end mt-5">
            <Button disabled={!docType} onClick={() => setStep('upload')}>Continue →</Button>
          </div>
        </Card>
      )}

      {step === 'upload' && docType && (
        <Card title="Upload Document" subtitle="Upload a clear photo or scan. Supported: JPG, PNG, PDF.">
          <UploadZone file={file} onFile={setFile} />
          <InfoBox variant="gold">
            Make sure the document is flat, well-lit, and all text is clearly readable.
          </InfoBox>
          <div className="flex justify-between mt-5">
            <Button variant="ghost" onClick={() => setStep('select')}>← Back</Button>
            <Button disabled={!canUpload} onClick={handleUpload}>Run OCR →</Button>
          </div>
        </Card>
      )}

      {step === 'processing' && (
        <Card>
          <Spinner label="Running OCR on your document…" />
          <p className="text-xs text-center text-brand-muted">This can take anywhere from a few seconds to a few minutes.</p>
        </Card>
      )}

      {step === 'entry' && docType && ocrResult && (() => {
        const isTradeDoc = FIELD_CONFIG[docType].length === 0;
        return (
          <div className="flex flex-col gap-4">
            <div className={`rounded-xl border px-4 py-3 text-sm flex items-center gap-3 ${ocrResult.needs_llm ? 'bg-brand-gold-light border-brand-gold text-brand-gold-dark' : 'bg-brand-green-light border-brand-green text-brand-green-dark'}`}>
              <span className="text-lg">{ocrResult.needs_llm ? '⚠️' : '✓'}</span>
              <div>
                <p className="font-semibold">OCR complete — {ocrResult.lines_detected} lines detected</p>
              </div>
            </div>

            <Card title="Extracted Fields" subtitle="All values detected automatically from the document.">
              <ExtractedFieldsPanel fields={ocrResult.extracted_fields} />
            </Card>

            {isTradeDoc ? (
              <div className="flex justify-between">
                <Button variant="ghost" onClick={backToUpload}>← Re-upload</Button>
                <Button variant="secondary" onClick={handleReset}>Start New →</Button>
              </div>
            ) : (
              <Card title="Enter Details Manually" subtitle="OCR will cross-check these against the extracted text.">
                <ManualEntryForm docType={docType} values={userFields} onChange={setField} />
                <InfoBox variant="gold">
                  All fields are required. Validation uses fuzzy matching so minor formatting differences are handled automatically.
                </InfoBox>
                <div className="flex justify-between mt-5">
                  <Button variant="ghost" onClick={backToUpload}>← Re-upload</Button>
                  <Button disabled={!canValidate} onClick={handleValidate}>Validate →</Button>
                </div>
              </Card>
            )}
          </div>
        );
      })()}

      {step === 'validating' && (
        <Card>
          <Spinner label="Comparing your input against OCR output…" />
        </Card>
      )}

      {step === 'results' && validation && docType && (
        <Card title="Validation Results" subtitle={`Request ID: ${validation.request_id}`}>
          <ComparisonTable result={validation} docType={docType} />
          <InfoBox>
            OCR-extracted values are authoritative. Mismatches should be reviewed — re-upload if the document image was unclear.
          </InfoBox>
          <div className="flex justify-end mt-5">
            <Button variant="secondary" onClick={handleReset}>Start New →</Button>
          </div>
        </Card>
      )}
    </div>
  );
};

export default OcrPage;
