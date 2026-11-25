import { useMutation, useQueryClient } from "@tanstack/react-query";
import { sourceKeys } from "@/features/sources/api/queries";
import { jobKeys } from "./queries";
import { cancelJob, retryFailed } from "./requests";

// Both change what the queue and the Files list show, so both refresh, whether the call worked or not.
function useRefresh() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: jobKeys.all }),
      queryClient.invalidateQueries({ queryKey: sourceKeys.all }),
    ]);
}

export function useCancelJob() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: cancelJob, onSettled: refresh });
}

export function useRetryFailed() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: retryFailed, onSettled: refresh });
}
