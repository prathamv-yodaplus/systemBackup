import React from 'react';
import { type VisionLlmAnalysis } from '../../service/types';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import ExtractedFieldsPanel from '../ocr/ExtractedFieldsPanel';

interface VisionLlmCardProps {
  result: VisionLlmAnalysis;
}

// Vision LLM has no OCR/preprocessing steps of its own — it reads the image directly —
// so unlike the v3/v6 cards, this only ever shows the JSON the model returned, no images.
const VisionLlmCard: React.FC<VisionLlmCardProps> = ({ result }) => {
  const hasRun = Object.keys(result).length > 0;
  const fields = result.fields ?? {};
  const hasFields = Object.keys(fields).length > 0;

  return (
    <Card title="Vision LLM" subtitle="Reads the image directly — no OCR step involved.">
      {!hasRun ? (
        <Badge variant="gray">Not run</Badge>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2 mb-4">
            {result.detected_doc_type && (
              <Badge variant="green">Detected: {result.detected_doc_type}</Badge>
            )}
            {typeof result.hint_confidence === 'number' && (
              <Badge variant={result.hint_confidence >= 0.75 ? 'green' : 'gold'}>
                Hint match {(result.hint_confidence * 100).toFixed(0)}%
              </Badge>
            )}
          </div>

          <div>
            <h4 className="text-xs font-bold text-brand-text uppercase tracking-wider mb-1.5">
              Extracted Fields
            </h4>
            {hasFields ? (
              <ExtractedFieldsPanel fields={fields} />
            ) : (
              <span className="text-brand-muted italic text-xs">No fields extracted</span>
            )}
          </div>
        </>
      )}
    </Card>
  );
};

export default VisionLlmCard;
