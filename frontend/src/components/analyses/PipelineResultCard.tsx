import React from 'react';
import { BASE } from '../../service/requestsApi';
import type { OcrPipelineAnalysis, OcrV6PipelineAnalysis } from '../../service/types';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import ExtractedFieldsPanel from '../ocr/ExtractedFieldsPanel';
import ImageGallery from './ImageGallery';

interface PipelineResultCardProps {
  title: string;
  subtitle: string;
  result: OcrPipelineAnalysis | OcrV6PipelineAnalysis;
}

const PipelineResultCard: React.FC<PipelineResultCardProps> = ({ title, subtitle, result }) => {
  const tables = 'tables' in result ? result.tables : [];
  const hasFields = result.extracted_fields && Object.keys(result.extracted_fields).length > 0;

  return (
    <Card title={title} subtitle={subtitle}>
      <div className="flex items-center gap-2 mb-4">
        {result.confidence !== null ? (
          <Badge variant={result.confidence >= 0.75 ? 'green' : 'gold'}>
            {(result.confidence * 100).toFixed(0)}% confidence
          </Badge>
        ) : (
          <Badge variant="gray">Not run</Badge>
        )}
        {result.needs_llm && <Badge variant="gold">Low confidence — LLM fallback used</Badge>}
      </div>

      <div>
        <h4 className="text-xs font-bold text-brand-text uppercase tracking-wider mb-1.5">
          Extracted Fields
        </h4>
        {hasFields ? (
          <ExtractedFieldsPanel fields={result.extracted_fields!} />
        ) : (
          <span className="text-brand-muted italic text-xs">No fields extracted</span>
        )}
      </div>

      {result.ocr_text && (
        <details className="mt-4">
          <summary className="text-xs font-bold text-brand-text uppercase tracking-wider cursor-pointer select-none">
            Raw OCR Text
          </summary>
          <pre className="mt-1.5 text-xs text-brand-muted whitespace-pre-wrap bg-gray-50 rounded-lg border border-brand-border p-3 max-h-48 overflow-y-auto">
            {result.ocr_text}
          </pre>
        </details>
      )}

      <div className="mt-4">
        <h4 className="text-xs font-bold text-brand-text uppercase tracking-wider mb-1.5">
          Step Images
        </h4>
        <ImageGallery paths={result.images} />
      </div>

      {tables.length > 0 && (
        <div className="mt-4">
          <h4 className="text-xs font-bold text-brand-text uppercase tracking-wider mb-1.5">
            Detected Tables
          </h4>
          <div className="flex flex-wrap gap-2">
            {tables.map((path) => (
              <a
                key={path}
                href={`${BASE}${path}`}
                target="_blank"
                rel="noreferrer"
                className="text-xs px-2.5 py-1 rounded-full bg-gray-100 text-brand-text hover:bg-brand-green-light hover:text-brand-green-dark transition-colors"
              >
                📊 {path.split('/').slice(-2, -1)[0]}/{path.split('/').pop()}
              </a>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
};

export default PipelineResultCard;
