export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database: string;
  ticket_count: number;
}

export interface QueueSummary {
  id: number;
  name: string;
  sla_minutes: number;
}

export interface QueueItem extends QueueSummary {
  ticket_count: number;
  urgent_count: number;
}

export interface MessageItem {
  id: number;
  ticket_id: number;
  sender_type: "customer" | "agent" | "system";
  is_internal_note: boolean;
  body: string;
  drafted_by_ai: boolean;
  created_at: string;
}

export interface TicketItem {
  id: number;
  ticket_number: string;
  customer_name: string;
  customer_email: string;
  subject: string;
  language: "english" | "hindi" | "hinglish" | "bangla" | "banglish";
  script: "latin" | "devanagari" | "bengali" | "mixed";
  category: "billing" | "technical" | "security incident" | "account" | "other";
  urgency: "low" | "medium" | "high" | "urgent";
  confidence: number;
  status: "open" | "in_progress" | "pending" | "resolved" | "closed";
  queue_id: number;
  queue: QueueSummary;
  sla_due_at: string;
  created_at: string;
  message_count: number;
  preview: string;
}

export interface TicketDetail extends TicketItem {
  messages: MessageItem[];
}

export interface TicketListResponse {
  items: TicketItem[];
  total: number;
  counts_by_queue: Record<string, number>;
  counts_by_language: Record<string, number>;
}

export interface PublicTicketPayload {
  customer_name: string;
  customer_email: string;
  subject: string;
  body: string;
}

export interface PublicTicketResponse {
  ticket_number: string;
  ticket: TicketItem;
  routing_reason: string;
  detected_keywords: string[];
}

export interface ImportTicketsResponse {
  imported: number;
  skipped: number;
  tickets: TicketItem[];
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        detail = data.detail.map((e: { msg: string }) => e.msg).join(", ");
      } else if (typeof data.error === "string") {
        detail = data.error;
      }
    } catch {
      // Keep generic error message when body is non-JSON.
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function fetchQueues(): Promise<QueueItem[]> {
  return request<QueueItem[]>("/api/queues");
}

export interface TicketFilterParams {
  queue?: string;
  language?: string;
  status?: string;
  urgency?: string;
  q?: string;
  limit?: number;
}

export function fetchTickets(params: TicketFilterParams): Promise<TicketListResponse> {
  const qs = new URLSearchParams();
  if (params.queue && params.queue !== "all") qs.set("queue", params.queue);
  if (params.language && params.language !== "all") qs.set("language", params.language);
  if (params.status && params.status !== "all") qs.set("status", params.status);
  if (params.urgency && params.urgency !== "all") qs.set("urgency", params.urgency);
  if (params.q && params.q.trim()) qs.set("q", params.q.trim());
  qs.set("limit", String(params.limit ?? 200));
  return request<TicketListResponse>(`/api/tickets?${qs.toString()}`);
}

export function fetchTicketDetail(ticketNumber: string): Promise<TicketDetail> {
  return request<TicketDetail>(`/api/tickets/${encodeURIComponent(ticketNumber)}`);
}

export function submitPublicTicket(payload: PublicTicketPayload): Promise<PublicTicketResponse> {
  return request<PublicTicketResponse>("/api/tickets/public", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function importTicketsJson(payload: unknown): Promise<ImportTicketsResponse> {
  return request<ImportTicketsResponse>("/api/tickets/import", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
