import { ApiFailure, failureFromBody } from "./client";
import type { JobOut } from "./types";

export interface UploadRequest {
  file: File;
  exercise: string;
  profileId: number | null;
  onProgress: (fraction: number) => void;
}

export interface RunningUpload {
  promise: Promise<JobOut>;
  cancel: () => void;
}

/** Start a form check. Uses XMLHttpRequest because fetch cannot report upload progress. */
export function uploadForAnalysis({ file, exercise, profileId, onProgress }: UploadRequest): RunningUpload {
  const xhr = new XMLHttpRequest();
  const promise = new Promise<JobOut>((resolve, reject) => {
    xhr.open("POST", "/api/v1/analysis/jobs");
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      if (xhr.status === 202 && xhr.response?.data) resolve(xhr.response.data as JobOut);
      else reject(failureFromBody(xhr.status, xhr.response));
    };
    xhr.onerror = () => reject(new ApiFailure(0, "unreachable", "The upload stopped because the FORMVISION server can't be reached. Check that it's running, then try again."));
    xhr.onabort = () => reject(new ApiFailure(0, "cancelled", "Upload cancelled."));

    const form = new FormData();
    form.append("exercise", exercise);
    if (profileId != null) form.append("profile_id", String(profileId));
    form.append("file", file);
    xhr.send(form);
  });
  return { promise, cancel: () => xhr.abort() };
}

/** The file being checked, kept in memory so the progress screen can show it developing. */
let pendingPreview: { jobId: string; url: string; isVideo: boolean } | null = null;

export function rememberPreview(jobId: string, file: File) {
  clearPreview();
  pendingPreview = { jobId, url: URL.createObjectURL(file), isVideo: file.type.startsWith("video/") };
}

export function previewFor(jobId: string) {
  return pendingPreview?.jobId === jobId ? pendingPreview : null;
}

export function clearPreview() {
  if (pendingPreview) URL.revokeObjectURL(pendingPreview.url);
  pendingPreview = null;
}
