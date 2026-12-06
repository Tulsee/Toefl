import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api } from "./api";
import type { Bootstrap, Dashboard, Mode, SectionId, TaskId, TaskInfo } from "./types";

export function useBootstrap() {
  return useQuery({ queryKey: ["bootstrap"], queryFn: () => api.get<Bootstrap>("/bootstrap"), staleTime: Infinity });
}

export function useTaskMap(): Record<string, TaskInfo> {
  const { data } = useBootstrap();
  return Object.fromEntries((data?.profile.tasks ?? []).map((t) => [t.id, t]));
}

export function useDashboard() {
  return useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.get<Dashboard>("/dashboard"),
    staleTime: 0,
    refetchOnWindowFocus: true,
  });
}

type StartArgs =
  | { kind: "drill"; task: TaskId; mode: Mode; skill?: string; level?: string; unseen_only?: boolean }
  | { kind: "generated" }
  | { kind: "daily" }
  | { kind: "section"; section: SectionId }
  | { kind: "form" | "practice_form"; form_id: string };

/** Create a session on the server and open the player. */
export function useStartSession() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (args: StartArgs) => api.post<{ id: string }>("/sessions", args),
    onSuccess: ({ id }) => {
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
      void qc.invalidateQueries({ queryKey: ["practice-filters"] });
      void qc.invalidateQueries({ queryKey: ["tests"] });
      navigate(`/session/${id}`);
    },
  });
}
