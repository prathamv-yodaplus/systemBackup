import React from 'react';
import { useAnalysisDetail } from '../../hooks/useAnalysisDetail';
import Card from '../ui/Card';
import Button from '../ui/Button';
import Spinner from '../ui/Spinner';
import InfoBox from '../ui/InfoBox';
import PipelineResultCard from './PipelineResultCard';
import VisionLlmCard from './VisionLlmCard';

interface AnalysisDetailPageProps {
  requestId: string;
  onBack: () => void;
}

const AnalysisDetailPage: React.FC<AnalysisDetailPageProps> = ({ requestId, onBack }) => {
  const { data, loading, error } = useAnalysisDetail(requestId);

  return (
    <div className="max-w-6xl mx-auto px-4 py-10">
      <div className="flex items-center justify-between mb-6">
        <div>
          <Button variant="ghost" size="sm" onClick={onBack} className="mb-2 -ml-2">← Back to analyses</Button>
          <h1 className="text-2xl font-extrabold text-brand-text tracking-tight">
            Analysis {requestId.slice(0, 8)}…
          </h1>
          {data && (
            <p className="text-sm text-brand-muted mt-1">
              {data.doc_type} · updated {data.updated_at ? new Date(data.updated_at).toLocaleString() : '—'}
            </p>
          )}
        </div>
      </div>

      {error && <InfoBox variant="red">{error}</InfoBox>}
      {data?.status === 'failed' && (
        <InfoBox variant="red">
          Pipeline failed{data.error_message ? `: ${data.error_message}` : '.'}
        </InfoBox>
      )}

      {loading ? (
        <Card><Spinner label="Loading analysis…" /></Card>
      ) : data?.status === 'processing' ? (
        <Card>
          <Spinner label="Still running in the background…" />
          <p className="text-xs text-center text-brand-muted">
            This updates automatically — feel free to navigate elsewhere and come back.
          </p>
        </Card>
      ) : data ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
          <PipelineResultCard
            title="PaddleOCR v3"
            subtitle="YOLO crop → plain OCR → text LLM extraction."
            result={data.ocr_v3}
          />
          <PipelineResultCard
            title="PaddleOCR v6 (Structure)"
            subtitle="YOLO crop → layout/table-aware OCR → text LLM extraction."
            result={data.ocr_v6}
          />
          <VisionLlmCard result={data.vision_llm} />
        </div>
      ) : null}
    </div>
  );
};

export default AnalysisDetailPage;
