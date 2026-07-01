import React from 'react';

const KEY_LABELS: Record<string, string> = {
  bl_number:   'B/L Number',
  awb_number:  'AWB Number',
  iec:         'IEC',
  gstin:       'GSTIN',
  trn:         'TRN',
  cbm:         'CBM (m³)',
  cth_hs_code: 'CTH / HS Code',
  hs_code:     'HS Code',
  bcd_rate:    'BCD Rate',
  bcd_amount:  'BCD Amount',
  igst_rate:   'IGST Rate',
  igst_amount: 'IGST Amount',
};

export function formatKey(key: string): string {
  return (
    KEY_LABELS[key] ??
    key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
  );
}

export function isEmpty(v: unknown): boolean {
  if (v === null || v === undefined || v === '') return true;
  if (Array.isArray(v)) return v.length === 0;
  if (typeof v === 'object') return Object.keys(v as object).length === 0;
  return false;
}

// ─── Leaf renderers ────────────────────────────────────────────────────────────

function Primitive({ value }: { value: unknown }) {
  const text = String(value);
  return (
    <span className="text-sm text-brand-text font-mono break-all">{text}</span>
  );
}

function PrimitiveArray({ items }: { items: unknown[] }) {
  return (
    <div className="flex flex-wrap gap-1">
      {items.map((item, i) => (
        <span
          key={i}
          className="bg-gray-100 text-brand-text text-xs px-2 py-0.5 rounded-full font-mono"
        >
          {String(item)}
        </span>
      ))}
    </div>
  );
}

// ─── Object rendered as indented key-value rows ────────────────────────────────

function ObjectRows({ obj }: { obj: Record<string, unknown> }) {
  const entries = Object.entries(obj).filter(([, v]) => !isEmpty(v));
  if (entries.length === 0) {
    return <span className="text-brand-muted italic text-xs">—</span>;
  }
  return (
    <div className="border-l-2 border-brand-border pl-3 space-y-1.5 mt-0.5">
      {entries.map(([key, value]) => {
        const complex = typeof value === 'object' && value !== null;
        return (
          <div
            key={key}
            className={complex ? 'flex flex-col gap-0.5' : 'flex items-start gap-3'}
          >
            <span className="text-xs font-medium text-brand-muted shrink-0 min-w-[110px]">
              {formatKey(key)}
            </span>
            <div className="flex-1 min-w-0">
              <FieldValue value={value} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ─── Array of objects rendered as a table ─────────────────────────────────────

function ObjectTable({ items }: { items: Record<string, unknown>[] }) {
  const keys = Object.keys(items[0]).filter(k =>
    items.some(row => !isEmpty(row[k]))
  );

  return (
    <div className="overflow-x-auto rounded-lg border border-brand-border mt-1">
      <table className="w-full text-xs border-collapse">
        <thead>
          <tr className="bg-brand-navy text-white">
            {keys.map(k => (
              <th
                key={k}
                className="px-2.5 py-2 text-left font-semibold whitespace-nowrap"
              >
                {formatKey(k)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((row, i) => (
            <tr key={i} className={i % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
              {keys.map(k => (
                <td
                  key={k}
                  className="px-2.5 py-2 border-t border-brand-border text-brand-text align-top max-w-[200px]"
                >
                  <FieldValue value={row[k]} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ─── Main component ────────────────────────────────────────────────────────────

interface FieldValueProps {
  value: unknown;
}

const FieldValue: React.FC<FieldValueProps> = ({ value }) => {
  if (isEmpty(value)) {
    return <span className="text-brand-muted italic text-xs">—</span>;
  }

  if (Array.isArray(value)) {
    const allObjects = value.every(
      item => typeof item === 'object' && item !== null && !Array.isArray(item)
    );
    return allObjects
      ? <ObjectTable items={value as Record<string, unknown>[]} />
      : <PrimitiveArray items={value} />;
  }

  if (typeof value === 'object') {
    return <ObjectRows obj={value as Record<string, unknown>} />;
  }

  return <Primitive value={value} />;
};

export default FieldValue;
