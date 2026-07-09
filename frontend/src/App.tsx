import React, { useState } from 'react';
import { ThemeProvider } from './theme/ThemeProvider';
import { usePollInFlightAnalyses } from './hooks/usePollInFlightAnalyses';
import OcrPage from './components/ocr/OcrPage';
import AnalysesListPage from './components/analyses/AnalysesListPage';
import AnalysisDetailPage from './components/analyses/AnalysisDetailPage';

type View = 'ocr' | 'analyses-list' | 'analyses-detail';

const App: React.FC = () => {
  const [view, setView] = useState<View>('ocr');
  const [selectedRequestId, setSelectedRequestId] = useState<string | null>(null);

  // Mounted here (not inside any page) so a background analysis keeps getting
  // polled no matter which view is currently showing.
  usePollInFlightAnalyses();

  const openAnalysis = (requestId: string) => {
    setSelectedRequestId(requestId);
    setView('analyses-detail');
  };

  return (
    <ThemeProvider>
      <nav className="border-b border-brand-border bg-brand-card">
        <div className="max-w-6xl mx-auto px-4 flex items-center gap-1">
          {(['ocr', 'analyses-list'] as const).map((v) => (
            <button
              key={v}
              onClick={() => setView(v)}
              className={`px-4 py-3 text-sm font-semibold border-b-2 transition-colors ${
                view === v || (v === 'analyses-list' && view === 'analyses-detail')
                  ? 'border-brand-green text-brand-green'
                  : 'border-transparent text-brand-muted hover:text-brand-text'
              }`}
            >
              {v === 'ocr' ? 'Validate Document' : 'Analyses'}
            </button>
          ))}
        </div>
      </nav>

      {view === 'ocr' && <OcrPage />}
      {view === 'analyses-list' && <AnalysesListPage onSelect={openAnalysis} />}
      {view === 'analyses-detail' && selectedRequestId && (
        <AnalysisDetailPage
          requestId={selectedRequestId}
          onBack={() => setView('analyses-list')}
        />
      )}
    </ThemeProvider>
  );
};

export default App;
