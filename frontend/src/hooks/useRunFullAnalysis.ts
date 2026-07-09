import * as requestsApi from '../service/requestsApi';
import { ApiError } from '../service/requestsApi';
import { useNewAnalysisStore } from '../store/newAnalysisStore';
import { useInFlightAnalysesStore } from '../store/inFlightAnalysesStore';
import type { DocType } from '../theme/tokens';

export function useRunFullAnalysis() {
  const { running, error, errorHints, setRunning, setError } = useNewAnalysisStore();
  const addInFlight = useInFlightAnalysesStore((s) => s.add);

  // Fire-and-forget: startAnalysis creates the request and kicks off the
  // background pipeline in one call, returning almost immediately — this does
  // NOT wait for the pipeline to finish. Once tracked in inFlightAnalysesStore,
  // usePollInFlightAnalyses (mounted at the App level) picks up the rest.
  const run = async (docType: DocType, file: File, onDone: (requestId: string) => void) => {
    setError(null);
    setRunning(true);
    try {
      const { request_id } = await requestsApi.startAnalysis(docType, file);
      addInFlight(request_id, docType);
      setRunning(false);
      onDone(request_id);
    } catch (e) {
      setError((e as Error).message, e instanceof ApiError ? e.hints : []);
      setRunning(false);
    }
  };

  return { running, error, errorHints, run };
}
