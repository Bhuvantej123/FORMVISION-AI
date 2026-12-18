import { ApiFailure, api, call, callVoid, failureFromBody } from "./client";
import type { LiveResult, LiveSessionOut, LiveUpdate } from "./types";

const UNREACHABLE = "The live check stopped because the FORMVISION server can't be reached. Check that it's running, then try again.";
const framesUrl = (id: string) => `/api/v1/live/sessions/${encodeURIComponent(id)}/frames`;

// openapi-fetch flattens tuple types such as skeleton edges, so restore the schema types (as hooks.ts does).
const asLiveSession = (value: unknown) => value as LiveSessionOut;
const asLiveResult = (value: unknown) => value as LiveResult;

export const startLive = (exercise: string, profileId: number | null): Promise<LiveSessionOut> =>
  call(api.POST("/api/v1/live/sessions", { body: { exercise, profile_id: profileId } })).then(asLiveSession);

export const finishLive = (id: string): Promise<LiveResult> =>
  call(api.POST("/api/v1/live/sessions/{session_id}/finish", { params: { path: { session_id: id } } })).then(asLiveResult);

export const discardLive = (id: string): Promise<void> =>
  callVoid(api.DELETE("/api/v1/live/sessions/{session_id}", { params: { path: { session_id: id } } }));

/** One camera frame. Plain fetch, because the generated client does not build multipart bodies. */
export async function sendFrame(id: string, frame: Blob, timestampMs: number): Promise<LiveUpdate> {
  const form = new FormData();
  form.append("file", frame, "frame.jpg");
  form.append("timestamp_ms", String(Math.round(timestampMs)));
  let response: Response;
  try {
    response = await fetch(framesUrl(id), { method: "POST", body: form });
  } catch {
    throw new ApiFailure(0, "unreachable", UNREACHABLE);
  }
  const body: unknown = await response.json().catch(() => undefined);
  if (!response.ok) throw failureFromBody(response.status, body);
  return (body as { data: LiveUpdate }).data;
}

/** Best effort when the page closes mid-set, so the server releases the session straight away. */
export function discardLiveOnExit(id: string) {
  void fetch(`/api/v1/live/sessions/${encodeURIComponent(id)}`, { method: "DELETE", keepalive: true }).catch(() => undefined);
}
