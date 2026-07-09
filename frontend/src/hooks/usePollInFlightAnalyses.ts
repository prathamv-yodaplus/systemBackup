import { useEffect } from 'react';
import * as requestsApi from '../service/requestsApi';
import { useInFlightAnalysesStore } from '../store/inFlightAnalysesStore';
import { useAnalysesListStore } from '../store/analysesListStore';

const POLL_INTERVAL_MS = 3000;

// Mount this ONCE at the App level, not inside a page component — that's what
// lets a background analysis keep getting checked regardless of which page is
// currently showing, and is why inFlightAnalysesStore (a module-level zustand
// singleton) is the thing tracking "is X still running", not page-local state.
export function usePollInFlightAnalyses() {
  useEffect(() => {
    const interval = setInterval(async () => {
      const { entries, updateStatus } = useInFlightAnalysesStore.getState();
      const processingIds = Object.keys(entries).filter((id) => entries[id].status === 'processing');
      if (processingIds.length === 0) return;

      let anyCompleted = false;
      await Promise.all(processingIds.map(async (requestId) => {
        try {
          const data = await requestsApi.getRequestAnalyses(requestId);
          if (data.status !== 'processing') {
            updateStatus(requestId, data.status);
            anyCompleted = true;
          }
        } catch {
          // Transient poll failure — try again next tick, don't flip status on a network blip.
        }
      }));

      if (anyCompleted) {
        useAnalysesListStore.getState().refresh();
      }
    }, POLL_INTERVAL_MS);

    return () => clearInterval(interval);
  }, []);
}
