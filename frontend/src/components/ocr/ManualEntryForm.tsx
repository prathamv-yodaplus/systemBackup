import React from 'react';
import { FIELD_CONFIG, type DocType } from '../../theme/tokens';

interface ManualEntryFormProps {
  docType: DocType;
  values: Record<string, string>;
  onChange: (key: string, value: string) => void;
  disabled?: boolean;
}

const ManualEntryForm: React.FC<ManualEntryFormProps> = ({ docType, values, onChange, disabled = false }) => {
  console.log("DocType:", docType);
  const fields = FIELD_CONFIG[docType];

  return (
    <div className="flex flex-col gap-4">
      <p className="text-xs font-semibold text-brand-muted">
        Enter details manually — OCR will cross-check these against the uploaded document.
      </p>
      {fields.map((f) => (
        <div key={f.key}>
          <label className="block text-xs font-semibold text-brand-text mb-1.5">
            {f.label} <span className="text-brand-red">*</span>
          </label>
          <input
            type="text"
            value={values[f.key] ?? ''}
            onChange={(e) => onChange(f.key, e.target.value)}
            placeholder={f.placeholder}
            disabled={disabled}
            className="w-full rounded-lg border border-brand-border px-3 py-2 text-sm text-brand-text placeholder:text-brand-muted
              focus:outline-none focus:border-brand-green focus:ring-1 focus:ring-brand-green
              disabled:bg-gray-50 disabled:cursor-not-allowed transition-colors"
          />
        </div>
      ))}
    </div>
  );
};

export default ManualEntryForm;
