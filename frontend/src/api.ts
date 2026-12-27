export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database: string;
  ticket_count: number;
}

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: "admin" | "agent";
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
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

export interface CorrectionItem {
  id: number;
  ticket_id: number;
  agent_id: number;
  agent_name: string;
  agent_email: string;
  old_queue_id: number | null;
  old_queue_name: string | null;
  new_queue_id: number | null;
  new_queue_name: string | null;
  old_category: string | null;
  new_category: string | null;
  reason: string;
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
  assigned_agent_id: number | null;
  assigned_agent: UserProfile | null;
  sla_due_at: string;
  sla_remaining_seconds: number;
  sla_breached: boolean;
  first_responded_at: string | null;
  resolved_at: string | null;
  created_at: string;
  message_count: number;
  preview: string;
}

export interface DraftReplyResponse {
  draft: string;
  language: string;
  script: string;
  source: "offline_template" | "gemini";
}

export interface QueueSlaMetric {
  queue: string;
  total: number;
  within_sla: number;
  breached: number;
  compliance_rate: number;
}

export interface MisclassifiedPair {
  language: string;
  old_category: string | null;
  new_category: string | null;
  old_queue: string | null;
  new_queue: string | null;
  count: number;
}

export interface ReportsSummary {
  total_tickets: number;
  counts_by_queue: Record<string, number>;
  counts_by_language: Record<string, number>;
  counts_by_urgency: Record<string, number>;
  counts_by_status: Record<string, number>;
  sla_compliance_rate: number;
  total_breached: number;
  sla_by_queue: QueueSlaMetric[];
  avg_first_response_minutes: number | null;
  avg_resolution_minutes: number | null;
  total_corrections: number;
  recent_corrections: CorrectionItem[];
  top_misclassified_pairs: MisclassifiedPair[];
}

export interface TicketDetail extends TicketItem {
  messages: MessageItem[];
  corrections: CorrectionItem[];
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

export interface TicketReroutePayload {
  new_queue?: string;
  new_category?: string;
  new_urgency?: string;
  reason: string;
}

export interface RoutingRuleItem {
  id: number;
  name: string;
  category: string | null;
  keyword: string | null;
  min_confidence: number;
  target_queue_id: number;
  target_queue: QueueSummary;
  priority: number;
  is_active: boolean;
}

export interface RoutingRuleCreatePayload {
  name: string;
  category?: string | null;
  keyword?: string | null;
  min_confidence: number;
  target_queue: string;
  priority: number;
  is_active: boolean;
}

export interface RoutingRuleUpdatePayload {
  name?: string;
  category?: string;
  clear_category?: boolean;
  keyword?: string;
  clear_keyword?: boolean;
  min_confidence?: number;
  target_queue?: string;
  priority?: number;
  is_active?: boolean;
}

export interface RoutingTestPayload {
  subject: string;
  body: string;
  confidence_override?: number | null;
}

export interface RoutingTestResponse {
  language: string;
  script: string;
  category: string;
  urgency: string;
  confidence: number;
  target_queue: string;
  routing_reason: string;
  matched_keywords: string[];
}

const API_BASE = (
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  ""
).replace(/\/$/, "");
const TOKEN_STORAGE_KEY = "cehpoint_helpdesk_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage quota / privacy mode errors.
  }
}

async function request<T>(
  path: string,
  init?: RequestInit,
  tokenOverride?: string | null
): Promise<T> {
  const token = tokenOverride !== undefined ? tokenOverride : getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((init?.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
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

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/health");
}

export function loginRequest(email: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>(
    "/api/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    },
    null
  );
}

export function fetchMe(token?: string | null): Promise<UserProfile> {
  return request<UserProfile>("/api/auth/me", undefined, token);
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

export function rerouteTicket(
  ticketNumber: string,
  payload: TicketReroutePayload
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(ticketNumber)}/reroute`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function fetchRules(): Promise<RoutingRuleItem[]> {
  return request<RoutingRuleItem[]>("/api/rules");
}

export function createRule(payload: RoutingRuleCreatePayload): Promise<RoutingRuleItem> {
  return request<RoutingRuleItem>("/api/rules", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateRule(
  ruleId: number,
  payload: RoutingRuleUpdatePayload
): Promise<RoutingRuleItem> {
  return request<RoutingRuleItem>(`/api/rules/${ruleId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteRule(ruleId: number): Promise<void> {
  return request<void>(`/api/rules/${ruleId}`, {
    method: "DELETE",
  });
}

export function testRouting(payload: RoutingTestPayload): Promise<RoutingTestResponse> {
  return request<RoutingTestResponse>("/api/rules/test", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchAgents(): Promise<UserProfile[]> {
  return request<UserProfile[]>("/api/agents");
}

export function assignTicket(
  ticketNumber: string,
  agentId?: number
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(ticketNumber)}/assign`,
    {
      method: "POST",
      body: JSON.stringify(agentId !== undefined ? { agent_id: agentId } : {}),
    }
  );
}

export function replyToTicket(
  ticketNumber: string,
  payload: { body: string; is_internal_note: boolean; drafted_by_ai?: boolean }
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(ticketNumber)}/reply`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function updateTicketStatus(
  ticketNumber: string,
  status: TicketItem["status"]
): Promise<TicketDetail> {
  return request<TicketDetail>(
    `/api/tickets/${encodeURIComponent(ticketNumber)}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }
  );
}

export function draftTicketReply(ticketNumber: string): Promise<DraftReplyResponse> {
  return request<DraftReplyResponse>(
    `/api/tickets/${encodeURIComponent(ticketNumber)}/draft-reply`,
    {
      method: "POST",
    }
  );
}

export function fetchReportsSummary(): Promise<ReportsSummary> {
  return request<ReportsSummary>("/api/reports/summary");
}
