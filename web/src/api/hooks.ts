import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, call, callPage, callVoid } from "./client";
import type { AnalysisResult, Profile, ProfileCreate, WorkoutCreate } from "./types";

/** Inference through the client widens the [from, to] tuples in pose_track.edges, so restore the generated type. */
const asAnalysisResult = (value: unknown) => value as AnalysisResult;

const PAGE_SIZE = 30;

// ---------------------------------------------------------------- reference data

export const useOptions = () =>
  useQuery({ queryKey: ["options"], queryFn: () => call(api.GET("/api/v1/options")), staleTime: Infinity });

export const useCatalog = () =>
  useQuery({ queryKey: ["catalog"], queryFn: () => call(api.GET("/api/v1/analysis/catalog")), staleTime: Infinity });

export const useExercises = (profileId?: number | null) =>
  useQuery({
    queryKey: ["exercises", profileId ?? null],
    queryFn: () => call(api.GET("/api/v1/exercises", { params: { query: profileId != null ? { profile_id: profileId } : {} } })),
    staleTime: 5 * 60_000,
  });

export const useExercise = (id: string) =>
  useQuery({
    queryKey: ["exercise", id],
    queryFn: () => call(api.GET("/api/v1/exercises/{exercise_id}", { params: { path: { exercise_id: id } } })),
    staleTime: 5 * 60_000,
  });

// ---------------------------------------------------------------- profiles and plans

export const useProfiles = () => useQuery({ queryKey: ["profiles"], queryFn: () => call(api.GET("/api/v1/profiles")) });

export const useProfile = (id: number | null) =>
  useQuery({
    queryKey: ["profile", id],
    enabled: id != null,
    retry: false,
    queryFn: () => call(api.GET("/api/v1/profiles/{profile_id}", { params: { path: { profile_id: id! } } })),
  });

export function useCreateProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ProfileCreate) => call(api.POST("/api/v1/profiles", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["profiles"] }),
  });
}

export function useUpdateProfile(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Profile) => call(api.PUT("/api/v1/profiles/{profile_id}", { params: { path: { profile_id: id } }, body })),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["profile", id] });
      client.invalidateQueries({ queryKey: ["profiles"] });
      client.invalidateQueries({ queryKey: ["plan", id] });
      client.invalidateQueries({ queryKey: ["exercises"] });
    },
  });
}

export function useDeleteProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => callVoid(api.DELETE("/api/v1/profiles/{profile_id}", { params: { path: { profile_id: id } } })),
    onSuccess: () => client.invalidateQueries(),
  });
}

export const usePlan = (id: number) =>
  useQuery({
    queryKey: ["plan", id],
    retry: false,
    queryFn: () => call(api.GET("/api/v1/profiles/{profile_id}/plan", { params: { path: { profile_id: id } } })),
  });

export function useGeneratePlan() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => call(api.POST("/api/v1/profiles/{profile_id}/plan", { params: { path: { profile_id: id } } })),
    onSuccess: (_data, id) => {
      client.invalidateQueries({ queryKey: ["plan", id] });
      client.invalidateQueries({ queryKey: ["progression", id] });
    },
  });
}

// ---------------------------------------------------------------- workouts and history

export const useWorkouts = (id: number) =>
  useInfiniteQuery({
    queryKey: ["workouts", id],
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      callPage(api.GET("/api/v1/profiles/{profile_id}/workouts", { params: { path: { profile_id: id }, query: { limit: PAGE_SIZE, offset: pageParam } } })),
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.data.length, 0);
      return loaded < last.meta.total ? loaded : undefined;
    },
  });

export function useLogWorkout(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: WorkoutCreate) => call(api.POST("/api/v1/profiles/{profile_id}/workouts", { params: { path: { profile_id: id } }, body })),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["workouts", id] });
      client.invalidateQueries({ queryKey: ["progress", id] });
      client.invalidateQueries({ queryKey: ["progression", id] });
    },
  });
}

export function useDeleteWorkout(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (workoutId: number) =>
      callVoid(api.DELETE("/api/v1/profiles/{profile_id}/workouts/{workout_id}", { params: { path: { profile_id: id, workout_id: workoutId } } })),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["workouts", id] });
      client.invalidateQueries({ queryKey: ["progress", id] });
      client.invalidateQueries({ queryKey: ["progression", id] });
    },
  });
}

export const useAnalyses = (id: number) =>
  useInfiniteQuery({
    queryKey: ["analyses", id],
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      callPage(api.GET("/api/v1/profiles/{profile_id}/analyses", { params: { path: { profile_id: id }, query: { limit: PAGE_SIZE, offset: pageParam } } })),
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.data.length, 0);
      return loaded < last.meta.total ? loaded : undefined;
    },
  });

export const useSavedAnalysis = (profileId: number, analysisId: number) =>
  useQuery({
    queryKey: ["saved-analysis", profileId, analysisId],
    retry: false,
    queryFn: () =>
      call(api.GET("/api/v1/profiles/{profile_id}/analyses/{analysis_id}", { params: { path: { profile_id: profileId, analysis_id: analysisId } } })).then(asAnalysisResult),
  });

// ---------------------------------------------------------------- progress

export const useProgress = (id: number) =>
  useQuery({
    queryKey: ["progress", id],
    queryFn: () => call(api.GET("/api/v1/profiles/{profile_id}/progress", { params: { path: { profile_id: id } } })),
  });

export const useProgression = (id: number, enabled = true) =>
  useQuery({
    queryKey: ["progression", id],
    enabled,
    retry: false,
    queryFn: () => call(api.GET("/api/v1/profiles/{profile_id}/progression", { params: { path: { profile_id: id } } })),
  });

export function useAcceptProgression(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { exercise_id: string; next_exercise_id: string }) =>
      call(api.POST("/api/v1/profiles/{profile_id}/progression/accept", { params: { path: { profile_id: id } }, body })),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["plan", id] });
      client.invalidateQueries({ queryKey: ["progression", id] });
    },
  });
}

// ---------------------------------------------------------------- analysis jobs

export const useJob = (jobId: string) =>
  useQuery({
    queryKey: ["job", jobId],
    retry: false,
    queryFn: () => call(api.GET("/api/v1/analysis/jobs/{job_id}", { params: { path: { job_id: jobId } } })),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "completed" || status === "failed" || query.state.error ? false : 600;
    },
  });

export const useJobResult = (jobId: string, enabled: boolean) =>
  useQuery({
    queryKey: ["job-result", jobId],
    enabled,
    retry: false,
    staleTime: Infinity,
    queryFn: () => call(api.GET("/api/v1/analysis/jobs/{job_id}/result", { params: { path: { job_id: jobId } } })).then(asAnalysisResult),
  });

export function useDeleteJob() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => callVoid(api.DELETE("/api/v1/analysis/jobs/{job_id}", { params: { path: { job_id: jobId } } })),
    onSuccess: (_data, jobId) => {
      client.removeQueries({ queryKey: ["job", jobId] });
      client.removeQueries({ queryKey: ["job-result", jobId] });
    },
  });
}
