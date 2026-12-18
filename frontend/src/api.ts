export type Registry = {
  models: { id: string; available: boolean }[];
  default: string;
  live: boolean;
  mock: boolean;
};
export type Row = Record<string, unknown>;
export type Reply = {
  conversation_id: string;
  model: string;
  mock: boolean;
  answer: string;
  notes: string[];
  status: "success" | "unsupported" | "empty" | "clarify";
  query: null | {
    metric: string;
    by: string;
    filters: { field: string; op: string; values: string[] }[];
    limit: number;
    sort: string;
  };
  data: Row[];
  metadata: {
    db_ms: number | null;
    elapsed_ms: number;
    context_used: boolean;
    response_model?: string;
    provider_calls?: number;
    usage: (Record<string, number | null> | null)[];
  };
};
const errors: Record<string, string> = {
  invalid_request: "Check your question and keep it under 1,001 characters.",
  output_truncated:
    "The model ran out of space before completing the analysis. Shorten the question or select another model.",
  empty_output:
    "The model returned no analysis. Refine the question or select another model.",
  invalid_query:
    "This model could not produce a valid analysis. Refine your question or select another model.",
  invalid_answer: "The answer could not be verified. Try a simpler question.",
  invalid_model: "That model is unavailable. Choose another model.",
  rate_limit: "Request limit reached. Wait before sending again.",
  budget_exhausted:
    "The session has reached its usage limit. Contact the owner.",
  result_limit: "Too many results. Narrow the period or department.",
  db_unavailable:
    "Database unavailable. Your chat is saved in this tab. Try again later.",
  release_unverified:
    "The dataset needs verification before it can be queried.",
  db_timeout: "Database timed out. Try a shorter period.",
  llm_unavailable:
    "The model did not respond. Your conversation is preserved. Try again later.",
  live_disabled:
    "Live inference is disabled. Ask the owner to start a live session.",
  offline: "Cannot reach Procurely. Check the local API connection.",
  timeout: "Response timed out. The server may still finish this request.",
};
async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  let response;
  try {
    response = await fetch("/api/" + path, {
      method,
      signal: AbortSignal.timeout(path === "chat" ? 120000 : 10000),
      ...(body
        ? {
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        : {}),
    });
  } catch (e) {
    throw new Error(
      e instanceof DOMException && e.name === "TimeoutError"
        ? errors.timeout
        : errors.offline,
    );
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw new Error(
      Object.hasOwn(errors, data?.status)
        ? errors[data.status]
        : response.status === 429
          ? errors.rate_limit
          : response.status >= 500
            ? "Procurely could not complete this request. Try again later."
            : errors.offline,
    );
  return data;
}
export const api = {
  models: () => request<Registry>("models"),
  health: () =>
    request<{ status: string; mock: boolean; live: boolean }>("health"),
  create: () => request<{ conversation_id: string }>("conversations", "POST"),
  clear: (id: string) =>
    request("conversations/" + encodeURIComponent(id), "DELETE"),
  chat: (question: string, model: string, conversation_id?: string) =>
    request<Reply>("chat", "POST", { question, model, conversation_id }),
};
export const modelName = (id: string) =>
  id
    .replace("flash-lite", "Flash Lite")
    .split("-")
    .map((w) => w[0]?.toUpperCase() + w.slice(1))
    .join(" ");
