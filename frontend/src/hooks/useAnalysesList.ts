import { useEffect } from 'react';
import { useAnalysesListStore } from '../store/analysesListStore';

export function useAnalysesList() {
  const { rows, loading, error, refresh } = useAnalysesListStore();

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return { rows, loading, error, refresh };
}
