import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRightLeft,
  Bot,
  Clock,
  History,
  Lock,
  Mail,
  MessageSquare,
  ShieldAlert,
  User,
  X,
} from "lucide-react";
import { fetchTicketDetail, rerouteTicket } from "../api";
import { useAuth } from "../AuthContext";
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
  onOpenLogin: () => void;
}

const QUEUES = ["security", "triage", "technical", "billing", "account", "other"];
const CATEGORIES = ["billing", "technical", "security incident", "account", "other"];
const URGENCIES = ["low", "medium", "high", "urgent"];

export function TicketDrawer({
  ticketNumber,
  onClose,
  onOpenLogin,
}: TicketDrawerProps) {
  const { isAgentOrAdmin } = useAuth();
  const queryClient = useQueryClient();

  const [newQueue, setNewQueue] = useState("");
  const [newCategory, setNewCategory] = useState("");
  const [newUrgency, setNewUrgency] = useState("");
  const [reason, setReason] = useState("");
  const [rerouteError, setRerouteError] = useState<string | null>(null);
  const [rerouteSuccess, setRerouteSuccess] = useState<string | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["ticket", ticketNumber],
    queryFn: () => fetchTicketDetail(ticketNumber!),
    enabled: Boolean(ticketNumber),
  });

  useEffect(() => {
    if (data) {
      setNewQueue(data.queue.name);
      setNewCategory(data.category);
      setNewUrgency(data.urgency);
      setReason("");
      setRerouteError(null);
      setRerouteSuccess(null);
    }
  }, [data?.ticket_number, data?.queue.name, data?.category, data?.urgency]);

  const rerouteMutation = useMutation({
    mutationFn: () =>
      rerouteTicket(ticketNumber!, {
        new_queue: newQueue !== data?.queue.name ? newQueue : undefined,
        new_category: newCategory !== data?.category ? newCategory : undefined,
        new_urgency: newUrgency !== data?.urgency ? newUrgency : undefined,
        reason: reason.trim(),
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["ticket", ticketNumber], updated);
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      queryClient.invalidateQueries({ queryKey: ["queues"] });
      setReason("");
      setRerouteError(null);
      setRerouteSuccess("Ticket rerouted and audit trail recorded.");
    },
    onError: (err) => {
      setRerouteSuccess(null);
      setRerouteError((err as Error).message);
    },
  });

  if (!ticketNumber) return null;

  const hasChanges =
    Boolean(data) &&
    (newQueue !== data!.queue.name ||
      newCategory !== data!.category ||
      newUrgency !== data!.urgency);

  const handleReroute = (e: React.FormEvent) => {
    e.preventDefault();
    setRerouteError(null);
    setRerouteSuccess(null);
    rerouteMutation.mutate();
  };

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
              <span className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-xs font-semibold text-blue-700">
                {ticketNumber}
              </span>
              {data && (
                <span
                  className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${
                    URGENCY_META[data.urgency]?.badgeClass || ""
                  }`}
                >
                  {data.urgency === "urgent" &&
                    data.category === "security incident" && (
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
              {/* Metadata Grid */}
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
                  <span className="text-slate-500">Queue &amp; SLA</span>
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
                  <span className="text-slate-500">Language &amp; Script</span>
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
                  <span className="text-slate-500">Category &amp; Confidence</span>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <span className="font-medium capitalize text-slate-900">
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

              {/* Agent / Admin Reroute Control */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    <ArrowRightLeft className="h-3.5 w-3.5 text-blue-700" />
                    Reroute Ticket
                  </h3>
                  {!isAgentOrAdmin && (
                    <button
                      type="button"
                      onClick={onOpenLogin}
                      className="text-xs font-medium text-blue-700 hover:underline"
                    >
                      Sign in as agent/admin
                    </button>
                  )}
                </div>

                {isAgentOrAdmin ? (
                  <form onSubmit={handleReroute} className="mt-3 space-y-3">
                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Queue
                        </label>
                        <select
                          value={newQueue}
                          onChange={(e) => setNewQueue(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs capitalize focus:border-blue-500 focus:outline-none"
                        >
                          {QUEUES.map((q) => (
                            <option key={q} value={q}>
                              {q}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Category
                        </label>
                        <select
                          value={newCategory}
                          onChange={(e) => setNewCategory(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs capitalize focus:border-blue-500 focus:outline-none"
                        >
                          {CATEGORIES.map((c) => (
                            <option key={c} value={c}>
                              {c}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Urgency
                        </label>
                        <select
                          value={newUrgency}
                          onChange={(e) => setNewUrgency(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs capitalize focus:border-blue-500 focus:outline-none"
                        >
                          {URGENCIES.map((u) => (
                            <option key={u} value={u}>
                              {u}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">
                        Reason for reroute (recorded in audit log)
                      </label>
                      <input
                        type="text"
                        required
                        minLength={3}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="e.g. Misclassified Banglish billing inquiry..."
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
                      />
                    </div>

                    {rerouteError && (
                      <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                        {rerouteError}
                      </div>
                    )}
                    {rerouteSuccess && (
                      <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                        {rerouteSuccess}
                      </div>
                    )}

                    <div className="flex justify-end">
                      <button
                        type="submit"
                        disabled={rerouteMutation.isPending || !hasChanges || reason.trim().length < 3}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                      >
                        <ArrowRightLeft className="h-3.5 w-3.5" />
                        {rerouteMutation.isPending ? "Rerouting..." : "Apply Reroute"}
                      </button>
                    </div>
                  </form>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">
                    Sign in with an agent or admin account to reroute this ticket and
                    log an audit correction.
                  </p>
                )}
              </div>

              {/* Reroute Audit History */}
              {data.corrections && data.corrections.length > 0 && (
                <div>
                  <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <History className="h-3.5 w-3.5" />
                    Reroute Audit History ({data.corrections.length})
                  </h3>
                  <div className="space-y-2">
                    {data.corrections.map((corr) => (
                      <div
                        key={corr.id}
                        className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-indigo-900">
                            {corr.agent_name}
                          </span>
                          <span className="text-[11px] text-slate-500">
                            {formatShortDateTime(corr.created_at)}
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-2 text-[11px] text-slate-700">
                          {corr.old_queue_name !== corr.new_queue_name && (
                            <span className="rounded border border-indigo-200 bg-white px-1.5 py-0.5 font-mono">
                              queue: {corr.old_queue_name} → {corr.new_queue_name}
                            </span>
                          )}
                          {corr.old_category !== corr.new_category && (
                            <span className="rounded border border-indigo-200 bg-white px-1.5 py-0.5 font-mono">
                              category: {corr.old_category} → {corr.new_category}
                            </span>
                          )}
                        </div>
                        <p className="mt-1.5 text-slate-700">{corr.reason}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Conversation Thread */}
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
                                ? "System Audit Note"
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
