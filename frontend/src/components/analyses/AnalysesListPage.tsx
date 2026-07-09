import React, { useMemo, useState } from 'react';
import { useAnalysesList } from '../../hooks/useAnalysesList';
import Card from '../ui/Card';
import Button from '../ui/Button';
import Badge from '../ui/Badge';
import Spinner from '../ui/Spinner';
import InfoBox from '../ui/InfoBox';
import NewAnalysisPanel from './NewAnalysisPanel';

interface AnalysesListPageProps {
  onSelect: (requestId: string) => void;
}

type SortKey = 'created_at' | 'doc_type' | 'confidence_v3' | 'confidence_v6';

function confidenceCell(value: number | null) {
  if (value === null) return <span className="text-brand-muted">—</span>;
  return (
    <Badge variant={value >= 0.75 ? 'green' : 'gold'}>{(value * 100).toFixed(0)}%</Badge>
  );
}

function statusCell(status: string, errorMessage: string | null) {
  if (status === 'processing') return <Badge variant="gold">Processing…</Badge>;
  if (status === 'failed') return <Badge variant="red">{errorMessage ? `Failed: ${errorMessage}` : 'Failed'}</Badge>;
  return <Badge variant="green">Done</Badge>;
}

const AnalysesListPage: React.FC<AnalysesListPageProps> = ({ onSelect }) => {
  const { rows, loading, error, refresh } = useAnalysesList();
  const [sortKey,    setSortKey]    = useState<SortKey>('created_at');
  const [sortDir,    setSortDir]    = useState<'asc' | 'desc'>('desc');
  const [showPanel,  setShowPanel]  = useState(false);

  const handleAnalysisDone = (requestId: string) => {
    setShowPanel(false);
    refresh();
    onSelect(requestId);
  };

  const sorted = useMemo(() => {
    const copy = [...rows];
    copy.sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      const cmp = typeof av === 'string' ? av.localeCompare(bv as string) : (av as number) - (bv as number);
      return sortDir === 'asc' ? cmp : -cmp;
    });
    return copy;
  }, [rows, sortKey, sortDir]);

  const toggleSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir('desc');
    }
  };

  const columns: { key: SortKey; label: string }[] = [
    { key: 'created_at',    label: 'Created' },
    { key: 'doc_type',      label: 'Doc Type' },
    { key: 'confidence_v3', label: 'V3 Confidence' },
    { key: 'confidence_v6', label: 'V6 Confidence' },
  ];

  return (
    <div className="max-w-5xl mx-auto px-4 py-10">
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-brand-text tracking-tight">Analyses</h1>
          <p className="text-sm text-brand-muted mt-1">
            Every document run through the OCR pipelines — click a row for the full v3 / v6 / vision-LLM breakdown.
          </p>
        </div>
        {!showPanel && (
          <Button onClick={() => setShowPanel(true)}>+ New Analysis</Button>
        )}
      </div>

      {showPanel && (
        <NewAnalysisPanel onDone={handleAnalysisDone} onCancel={() => setShowPanel(false)} />
      )}

      {error && <InfoBox variant="red">{error}</InfoBox>}

      {loading ? (
        <Card><Spinner label="Loading analyses…" /></Card>
      ) : sorted.length === 0 ? (
        <Card>
          <p className="text-sm text-brand-muted text-center py-6">
            No analyses yet — upload a document to get started.
          </p>
        </Card>
      ) : (
        <div className="bg-brand-card rounded-2xl border border-brand-border shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="bg-brand-navy text-white">
                  <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Request ID</th>
                  {columns.map((col) => (
                    <th
                      key={col.key}
                      onClick={() => toggleSort(col.key)}
                      className="px-4 py-3 text-left font-semibold whitespace-nowrap cursor-pointer select-none hover:bg-white/10"
                    >
                      {col.label}
                      {sortKey === col.key && (sortDir === 'asc' ? ' ▲' : ' ▼')}
                    </th>
                  ))}
                  <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Vision LLM</th>
                  <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Status</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((row, i) => (
                  <tr
                    key={row.request_id}
                    onClick={() => onSelect(row.request_id)}
                    className={`cursor-pointer border-t border-brand-border hover:bg-brand-green-light/40 transition-colors ${i % 2 === 0 ? 'bg-white' : 'bg-gray-50'}`}
                  >
                    <td className="px-4 py-2.5 font-mono text-xs text-brand-text">
                      {row.request_id.slice(0, 8)}…
                    </td>
                    <td className="px-4 py-2.5 text-brand-muted whitespace-nowrap">
                      {new Date(row.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5">
                      {row.doc_type ? <Badge variant="gray">{row.doc_type}</Badge> : '—'}
                    </td>
                    <td className="px-4 py-2.5">{confidenceCell(row.confidence_v3)}</td>
                    <td className="px-4 py-2.5">{confidenceCell(row.confidence_v6)}</td>
                    <td className="px-4 py-2.5">
                      {row.has_vision_llm ? <Badge variant="green">Yes</Badge> : <Badge variant="gray">No</Badge>}
                    </td>
                    <td className="px-4 py-2.5">{statusCell(row.status, row.error_message)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export default AnalysesListPage;
