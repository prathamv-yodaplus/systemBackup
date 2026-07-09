import React, { useState } from 'react';
import { useRunFullAnalysis } from '../../hooks/useRunFullAnalysis';
import { type DocType } from '../../theme/tokens';
import Card from '../ui/Card';
import Button from '../ui/Button';
import InfoBox from '../ui/InfoBox';
import Spinner from '../ui/Spinner';
import DocTypeSelector from '../ocr/DocTypeSelector';
import UploadZone from '../ocr/UploadZone';

interface NewAnalysisPanelProps {
  onDone: (requestId: string) => void;
  onCancel: () => void;
}

// Runs all 3 pipelines (v3, v6, vision LLM) on one upload via POST /result-analyses —
// distinct from the single-pipeline flow in OcrPage, which only runs v3.
const NewAnalysisPanel: React.FC<NewAnalysisPanelProps> = ({ onDone, onCancel }) => {
  const [docType, setDocType] = useState<DocType | null>(null);
  const [file,     setFile]     = useState<File | null>(null);
  const { running, error, errorHints, run } = useRunFullAnalysis();

  const canRun = !!docType && !!file && !running;

  const handleRun = () => {
    if (!docType || !file) return;
    run(docType, file, onDone);
  };

  return (
    <Card title="New Analysis" subtitle="Runs PaddleOCR v3, PaddleOCR v6, and the vision LLM on the same upload." className="mb-6">
      {error && (
        <InfoBox variant="red">
          <div>
            <p className="font-semibold">{error}</p>
            {errorHints.length > 0 && (
              <ul className="mt-1.5 space-y-0.5">
                {errorHints.map((hint, i) => <li key={i}>• {hint}</li>)}
              </ul>
            )}
          </div>
        </InfoBox>
      )}

      {running ? (
        <>
          <Spinner label="Starting analysis…" />
          <p className="text-xs text-center text-brand-muted">
            The pipeline runs in the background
          </p>
        </>
      ) : (
        <>
          <DocTypeSelector value={docType} onChange={setDocType} />
          <div className="mt-4">
            <UploadZone file={file} onFile={setFile} />
          </div>
          <div className="flex justify-between mt-5">
            <Button variant="ghost" onClick={onCancel}>Cancel</Button>
            <Button disabled={!canRun} onClick={handleRun}>Run All Pipelines →</Button>
          </div>
        </>
      )}
    </Card>
  );
};

export default NewAnalysisPanel;
