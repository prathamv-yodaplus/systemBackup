import React from 'react';
import FieldValue, { formatKey, isEmpty } from '../ui/FieldValue';

interface ExtractedFieldsPanelProps {
  fields: Record<string, unknown>;
}

const ExtractedFieldsPanel: React.FC<ExtractedFieldsPanelProps> = ({ fields }) => {
  const entries = Object.entries(fields).filter(
    ([key, v]) => key !== 'document_type' && !isEmpty(v)
  );

  if (entries.length === 0) return null;

  return (
    <div className="divide-y divide-brand-border">
      {entries.map(([key, value]) => {
        const isComplex = typeof value === 'object' && value !== null;

        if (isComplex) {
          return (
            <div key={key} className="py-3">
              <span className="text-xs font-bold text-brand-text uppercase tracking-wider">
                {formatKey(key)}
              </span>
              <div className="mt-1.5">
                <FieldValue value={value} />
              </div>
            </div>
          );
        }

        return (
          <div key={key} className="flex items-start justify-between gap-4 py-2.5">
            <span className="text-xs font-medium text-brand-muted min-w-[140px] shrink-0 pt-0.5">
              {formatKey(key)}
            </span>
            <div className="text-right">
              <FieldValue value={value} />
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default ExtractedFieldsPanel;
