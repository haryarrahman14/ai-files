import { useMutation, useQueryClient } from "@tanstack/react-query";
import { jobKeys } from "@/features/jobs/api/queries";
import { sourceKeys } from "./queries";
import { deleteSource, reindexSource, setSourceCollection, uploadSource } from "./requests";

export function useUploadSource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: uploadSource,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: sourceKeys.list }),
  });
}

export function useSetSourceCollection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: setSourceCollection,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: sourceKeys.all }),
  });
}

export function useDeleteSource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deleteSource,
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: sourceKeys.detail(id) });
      return queryClient.invalidateQueries({ queryKey: sourceKeys.list });
    },
  });
}

export function useReindexSource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: reindexSource,
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: sourceKeys.all }),
        queryClient.invalidateQueries({ queryKey: jobKeys.all }),
      ]),
  });
}
