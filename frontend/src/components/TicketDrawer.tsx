import { useQuery } from "@tanstack/react-query";
import {
  Clock,
  Lock,
  Mail,
  ShieldAlert,
  User,
  X,
  Bot,
  MessageSquare,
} from "lucide-react";
import { fetchTicketDetail } from "../api";
import {
  LANGUAGE_META,
  QUEUE_META,
  STATUS_META,
  URGENCY_META,
  formatShortDateTime,
  formatSlaMinutes,
} from "../lib/format";

interface TicketDrawerProps {
  ticketNumber: string | null;
  onClose: () => void;
}

export function TicketDrawer({ ticketNumber, onClose }: TicketDrawerProps) {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["ticket", ticketNumber],
    queryFn: () => fetchTicketDetail(ticketNumber!),
    enabled: Boolean(ticketNumber),
  });

  if (!ticketNumber) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="absolute inset-0 bg-slate-900/25 backdrop-blur-[1px]"
        onClick={onClose}
      />
      <aside className="relative z-10 flex h-full w-full max-w-xl flex-col border-l border-slate-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div className="min-w-0 pr-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-blue-700 bg-blue-50 border border-blue-200 rounded px-2 py-0.5">
                {ticketNumber}
              </span>
              {data && (
                <span
                  className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${
                    URGENCY_META[data.urgency]?.badgeClass || ""
                  }`}
                >
                  {data.urgency === "urgent" && data.category === "security incident" && (
                    <ShieldAlert className="mr-1 h-3 w-3" />
                  )}
                  {URGENCY_META[data.urgency]?.label || data.urgency}
                </span>
              )}
              {data && (
                <span
                  className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${
                    STATUS_META[data.status]?.badgeClass || ""
                  }`}
                >
                  {STATUS_META[data.status]?.label || data.status}
                </span>
              )}
            </div>
            <h2 className="indic-text mt-2 text-base font-semibold text-slate-900">
              {data?.subject || "Loading ticket..."}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close ticket details"
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5">
          {isLoading && (
            <div className="py-12 text-center text-sm text-slate-500">
              Loading ticket conversation...
            </div>
          )}

          {isError && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {(error as Error).message}
            </div>
          )}

          {data && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
                <div>
                  <span className="text-slate-500">Customer</span>
                  <div className="indic-text mt-0.5 flex items-center gap-1.5 font-medium text-slate-900">
                    <User className="h-3.5 w-3.5 text-slate-400" />
                    <span className="truncate">{data.customer_name}</span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-1.5 text-slate-500">
                    <Mail className="h-3 w-3 text-slate-400" />
                    <span className="truncate">{data.customer_email}</span>
                  </div>
                </div>

                <div>
                  <span className="text-slate-500">Queue & SLA</span>
                  <div className="mt-0.5 flex items-center gap-2">
                    <span
                      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-medium ${
                        QUEUE_META[data.queue.name]?.badgeClass || ""
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          QUEUE_META[data.queue.name]?.dotClass || "bg-slate-400"
                        }`}
                      />
                      {QUEUE_META[data.queue.name]?.label || data.queue.name}
                    </span>
                    <span className="text-slate-600">
                      {formatSlaMinutes(data.queue.sla_minutes)}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center gap-1 text-slate-500">
                    <Clock className="h-3 w-3" />
                    Due {formatShortDateTime(data.sla_due_at)}
                  </div>
                </div>

                <div>
                  <span className="text-slate-500">Language & Script</span>
                  <div className="mt-1 flex items-center gap-2">
                    <span
                      className={`rounded border px-2 py-0.5 font-medium ${
                        LANGUAGE_META[data.language]?.badgeClass || ""
                      }`}
                    >
                      {LANGUAGE_META[data.language]?.label || data.language} (
                      {LANGUAGE_META[data.language]?.native || data.language})
                    </span>
                    <span className="capitalize text-slate-600">{data.script}</span>
                  </div>
                </div>

                <div>
                  <span className="text-slate-500">Category & Confidence</span>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <span className="capitalize font-medium text-slate-900">
                      {data.category}
                    </span>
                    <span className="font-mono font-semibold text-slate-700">
                      {Math.round(data.confidence * 100)}%
                    </span>
                  </div>
                  <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                    <div
                      className="h-full rounded-full bg-blue-600"
                      style={{ width: `${Math.round(data.confidence * 100)}%` }}
                    />
                  </div>
                </div>
              </div>

              <div>
                <h3 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <MessageSquare className="h-3.5 w-3.5" />
                  Conversation Thread ({data.messages.length})
                </h3>
                <div className="space-y-3">
                  {data.messages.map((msg) => {
                    const isSystem = msg.sender_type === "system" || msg.is_internal_note;
                    return (
                      <div
                        key={msg.id}
                        className={`rounded-xl border p-4 text-sm ${
                          isSystem
                            ? "border-amber-200 bg-amber-50/60"
                            : "border-slate-200 bg-white"
                        }`}
                      >
                        <div className="mb-1.5 flex items-center justify-between text-xs">
                          <span className="flex items-center gap-1.5 font-medium text-slate-700">
                            {isSystem ? (
                              <Lock className="h-3.5 w-3.5 text-amber-600" />
                            ) : msg.sender_type === "agent" ? (
                              <Bot className="h-3.5 w-3.5 text-blue-600" />
                            ) : (
                              <User className="h-3.5 w-3.5 text-slate-500" />
                            )}
                            <span className="capitalize">
                              {isSystem
                                ? "System Routing Note"
                                : msg.sender_type === "customer"
                                  ? data.customer_name
                                  : "Support Agent"}
                            </span>
                          </span>
                          <span className="text-slate-400">
                            {formatShortDateTime(msg.created_at)}
                          </span>
                        </div>
                        <p className="indic-text whitespace-pre-wrap text-slate-800">
                          {msg.body}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
