import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fraudApi } from '../services/endpoints';
import type { ReplayStatusResponse } from '../types/api';

export function useReplayControls() {
  const queryClient = useQueryClient();

  const statusQuery = useQuery<ReplayStatusResponse>({
    queryKey: ['streamStatus'],
    queryFn: fraudApi.getStreamStatus,
    refetchInterval: (query) => {
      return query.state.data?.status === 'RUNNING' ? 1000 : 3000;
    },
  });

  const invalidateAllStream = () => {
    queryClient.invalidateQueries({ queryKey: ['streamStatus'] });
    queryClient.invalidateQueries({ queryKey: ['streamMetrics'] });
    queryClient.invalidateQueries({ queryKey: ['recentEvents'] });
    queryClient.invalidateQueries({ queryKey: ['recentAlerts'] });
  };

  const startMutation = useMutation({
    mutationFn: (params?: { rate?: number; max_events?: number; model_name?: string; continuous?: boolean }) =>
      fraudApi.startReplay(params),
    onSuccess: invalidateAllStream,
  });

  const pauseMutation = useMutation({
    mutationFn: fraudApi.pauseReplay,
    onSuccess: invalidateAllStream,
  });

  const resumeMutation = useMutation({
    mutationFn: fraudApi.resumeReplay,
    onSuccess: invalidateAllStream,
  });

  const stopMutation = useMutation({
    mutationFn: fraudApi.stopReplay,
    onSuccess: invalidateAllStream,
  });

  const resetMutation = useMutation({
    mutationFn: fraudApi.resetReplay,
    onSuccess: invalidateAllStream,
  });

  const stepMutation = useMutation({
    mutationFn: fraudApi.stepReplay,
    onSuccess: invalidateAllStream,
  });

  const speedMutation = useMutation({
    mutationFn: (rate: number) => fraudApi.setReplaySpeed(rate),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['streamStatus'] }),
  });

  const limitMutation = useMutation({
    mutationFn: (limit: number | null) => fraudApi.setReplayLimit(limit),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['streamStatus'] }),
  });

  return {
    status: statusQuery.data,
    isLoading: statusQuery.isLoading,
    isError: statusQuery.isError,
    refetch: statusQuery.refetch,
    start: startMutation.mutateAsync,
    isStarting: startMutation.isPending,
    pause: pauseMutation.mutateAsync,
    isPausing: pauseMutation.isPending,
    resume: resumeMutation.mutateAsync,
    isResuming: resumeMutation.isPending,
    stop: stopMutation.mutateAsync,
    isStopping: stopMutation.isPending,
    reset: resetMutation.mutateAsync,
    isResetting: resetMutation.isPending,
    step: stepMutation.mutateAsync,
    isStepping: stepMutation.isPending,
    setSpeed: speedMutation.mutateAsync,
    setLimit: limitMutation.mutateAsync,
  };
}
