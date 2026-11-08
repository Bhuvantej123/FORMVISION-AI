import createClient from "openapi-fetch";

import type { paths } from "./schema";

export const api = createClient<paths>({ baseUrl: "" });

export interface FieldProblem {
  field?: string;
  message?: string;
}

/** Any failed request. The message is written for the person using the app. */
export class ApiFailure extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: FieldProblem[];

  constructor(status: number, code: string, message: string, details: FieldProblem[] = []) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const UNREACHABLE = "The FORMVISION server can't be reached. Check that it's running, then try again.";

export function failureFromBody(status: number, body: unknown): ApiFailure {
  const error = (body as { error?: { code?: string; message?: string; details?: FieldProblem[] } } | undefined)?.error;
  return new ApiFailure(status, error?.code ?? "unexpected", error?.message ?? "The server sent an unexpected response. Please try again.", error?.details ?? []);
}

interface Reply<D> {
  data?: D;
  error?: unknown;
  response: Response;
}

async function settle<D>(request: Promise<Reply<D>>): Promise<Reply<D>> {
  let reply: Reply<D>;
  try {
    reply = await request;
  } catch {
    throw new ApiFailure(0, "unreachable", UNREACHABLE);
  }
  if (!reply.response.ok) throw failureFromBody(reply.response.status, reply.error);
  return reply;
}

/** Await a request and return its `data`, or throw an ApiFailure. */
export async function call<T>(request: Promise<Reply<{ data: T }>>): Promise<T> {
  const reply = await settle(request);
  return reply.data!.data;
}

/** The same, for paged lists, keeping the total. */
export async function callPage<T, M>(request: Promise<Reply<{ data: T; meta: M }>>): Promise<{ data: T; meta: M }> {
  const reply = await settle(request);
  return reply.data!;
}

export async function callVoid(request: Promise<Reply<unknown>>): Promise<void> {
  await settle(request);
}
