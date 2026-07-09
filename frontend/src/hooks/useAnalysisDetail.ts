import { useEffect } from 'react';
import * as requestsApi from '../service/requestsApi';
import { ApiError } from '../service/requestsApi';
import { useAnalysisDetailStore } from '../store/analysisDetailStore';

const POLL_INTERVAL_MS = 3000;

export function useAnalysisDetail(requestId: string) {
  const { data, loading, error, setData, setLoading, setError } = useAnalysisDetailStore();

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const fetchOnce = (showLoading: boolean) => {
      if (showLoading) setLoading(true);
      requestsApi.getRequestAnalyses(requestId)
        .then((res) => {
          if (cancelled) return;
          setData(res);
          // Still running in the background — keep checking until it's done or failed.
          if (res.status === 'processing') {
            timer = setTimeout(() => fetchOnce(false), POLL_INTERVAL_MS);
          }
        })
        .catch((e) => { if (!cancelled) setError(e instanceof ApiError ? e.message : (e as Error).message); })
        .finally(() => { if (!cancelled && showLoading) setLoading(false); });
    };

    setError(null);
    fetchOnce(true);

    return () => { cancelled = true; if (timer) clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestId]);

  return { data, loading, error };
}
