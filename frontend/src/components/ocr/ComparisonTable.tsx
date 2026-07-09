import React from 'react';
import type { ValidationResult, FieldValidation } from '../../service/types';
import Badge from '../ui/Badge';
import { FIELD_CONFIG, type DocType } from '../../theme/tokens';

const statusBadge = (status: FieldValidation['status']) => {
  const map = {
    match:            { variant: 'green', label: '✓ Match' },
    partial:          { variant: 'gold',  label: '~ Partial' },
    mismatch:         { variant: 'red',   label: '✗ Mismatch' },
    not_found_in_ocr: { variant: 'gray',  label: '— Not found' },
  } as const;
  const { variant, label } = map[status] ?? map.not_found_in_ocr;
  return <Badge variant={variant}>{label}</Badge>;
};

interface ComparisonTableProps {
  result: ValidationResult;
  docType: DocType;
}

const ComparisonTable: React.FC<ComparisonTableProps> = ({ result, docType }) => {
  const fields   = FIELD_CONFIG[docType];
  const accuracy = Math.round(result.overall_accuracy * 100);

  return (
    <div className="fade-in">
      <div className={`flex items-center gap-3 rounded-xl border p-4 mb-4 ${accuracy >= 90 ? 'bg-brand-green-light border-brand-green' : accuracy >= 60 ? 'bg-brand-gold-light border-brand-gold' : 'bg-brand-red-light border-brand-red'}`}>
        <div className={`w-10 h-10 rounded-full flex items-center justify-center text-white font-bold text-sm shrink-0 ${accuracy >= 90 ? 'bg-brand-green' : accuracy >= 60 ? 'bg-brand-gold' : 'bg-brand-red'}`}>
          {accuracy}%
        </div>
        <div>
          <p className="text-sm font-bold">{accuracy >= 90 ? 'All checks passed ✓' : accuracy >= 60 ? 'Partial match — review required' : 'Low match'}</p>
        </div>
      </div>

      <div className="rounded-xl border border-brand-border overflow-hidden">
        <div className="grid grid-cols-[1.5fr_1fr_1fr_100px] bg-brand-navy text-white text-xs font-semibold px-3 py-2 gap-3">
          <span>Field</span>
          <span>You Entered</span>
          <span>OCR Extracted</span>
          <span className="text-center">Result</span>
        </div>
        {fields.map((f, i) => {
          const fv     = result.fields[f.key];
          const rowBg  = i % 2 === 0 ? 'bg-white' : 'bg-gray-50';
          return (
            <div key={f.key} className={`grid grid-cols-[1.5fr_1fr_1fr_100px] px-3 py-2.5 gap-3 border-t border-brand-border items-center ${rowBg}`}>
              <span className="text-xs font-semibold text-brand-text">{f.label}</span>
              <span className="text-xs text-brand-muted truncate">{fv?.user_value ?? '—'}</span>
              <span className="text-xs text-brand-text truncate">{fv?.ocr_value ?? <span className="text-brand-muted italic">not detected</span>}</span>
              <div className="flex justify-center">
                {fv ? statusBadge(fv.status) : <Badge variant="gray">—</Badge>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ComparisonTable;
