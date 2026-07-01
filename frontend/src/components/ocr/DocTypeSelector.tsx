import React from 'react';
import { DOC_TYPES, type DocType } from '../../theme/tokens';

interface DocTypeSelectorProps {
  value: DocType | null;
  onChange: (v: DocType) => void;
}

const DocTypeSelector: React.FC<DocTypeSelectorProps> = ({ value, onChange }) => (
  <div>
    <p className="text-xs font-semibold text-brand-muted mb-3">Select Document Type</p>
    <div className="grid grid-cols-3 gap-3">
      {DOC_TYPES.map((doc) => {
        const selected = value === doc.value;
        return (
          <button
            key={doc.value}
            type="button"
            onClick={() => onChange(doc.value)}
            className={`flex flex-col items-center gap-2 p-4 rounded-xl border-2 transition-all cursor-pointer
              ${selected
                ? 'border-brand-green bg-brand-green-light text-brand-green-dark'
                : 'border-brand-border bg-white text-brand-muted hover:border-brand-green hover:bg-brand-green-light'
              }`}
          >
            <span className="text-2xl">{doc.icon}</span>
            <span className="text-xs font-semibold text-center leading-tight">{doc.label}</span>
          </button>
        );
      })}
    </div>
  </div>
);

export default DocTypeSelector;
