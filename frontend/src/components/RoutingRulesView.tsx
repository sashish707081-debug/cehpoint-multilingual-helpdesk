import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  FlaskConical,
  Lock,
  Pencil,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import {
  RoutingRuleItem,
  RoutingTestResponse,
  createRule,
  deleteRule,
  fetchRules,
  testRouting,
  updateRule,
} from "../api";
import { useAuth } from "../AuthContext";
import { LANGUAGE_META, QUEUE_META, URGENCY_META } from "../lib/format";

interface RoutingRulesViewProps {
  onOpenLogin: () => void;
}

const QUEUES = ["security", "triage", "technical", "billing", "account", "other"];
const CATEGORIES = ["", "security incident", "billing", "technical", "account", "other"];

export function RoutingRulesView({ onOpenLogin }: RoutingRulesViewProps) {
  const { user, isAdmin } = useAuth();
  const queryClient = useQueryClient();

  const [editingRuleId, setEditingRuleId] = useState<number | null>(null);
  const [editDraft, setEditDraft] = useState<{
    name: string;
    category: string;
    keyword: string;
    min_confidence: string;
    target_queue: string;
    priority: string;
  } | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [newRule, setNewRule] = useState({
    name: "",
    category: "",
    keyword: "",
    min_confidence: "0.5",
    target_queue: "triage",
    priority: "50",
    is_active: true,
  });

  const [testSubject, setTestSubject] = useState("Ransomware attack");
  const [testBody, setTestBody] = useState(
    "আমাদের অফিস সার্ভারে সব ফাইল এনক্রিপ্ট হয়ে গেছে। এখনই সাহায্য করুন।"
  );
  const [confidenceOverride, setConfidenceOverride] = useState("");
  const [testResult, setTestResult] = useState<RoutingTestResponse | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const rulesQuery = useQuery({
    queryKey: ["rules"],
    queryFn: fetchRules,
    enabled: isAdmin,
  });

  const invalidateRules = () => {
    queryClient.invalidateQueries({ queryKey: ["rules"] });
  };

  const createMutation = useMutation({
    mutationFn: createRule,
    onSuccess: () => {
      invalidateRules();
      setShowCreate(false);
      setNewRule({
        name: "",
        category: "",
        keyword: "",
        min_confidence: "0.5",
        target_queue: "triage",
        priority: "50",
        is_active: true,
      });
      setActionError(null);
    },
    onError: (err) => setActionError((err as Error).message),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Parameters<typeof updateRule>[1] }) =>
      updateRule(id, payload),
    onSuccess: () => {
      invalidateRules();
      setEditingRuleId(null);
      setEditDraft(null);
      setActionError(null);
    },
    onError: (err) => setActionError((err as Error).message),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteRule,
    onSuccess: () => {
      invalidateRules();
      setActionError(null);
    },
    onError: (err) => setActionError((err as Error).message),
  });

  const testMutation = useMutation({
    mutationFn: testRouting,
    onSuccess: (data) => {
      setTestResult(data);
      setActionError(null);
    },
    onError: (err) => setActionError((err as Error).message),
  });

  if (!isAdmin) {
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-10 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700">
          <Lock className="h-6 w-6" />
        </div>
        <h2 className="mt-4 text-lg font-semibold text-slate-900">
          Admin Access Required
        </h2>
        <p className="mt-2 text-sm text-slate-500">
          {user
            ? `You are currently signed in as ${user.full_name} (${user.role}). Only administrators can view, edit, or test routing rules.`
            : "Sign in with an administrator account to manage routing rules, priorities, active status, and low-confidence triage thresholds."}
        </p>
        <button
          type="button"
          onClick={onOpenLogin}
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-800"
        >
          <ShieldCheck className="h-4 w-4" />
          Sign In as Admin
        </button>
      </div>
    );
  }

  const rules = rulesQuery.data || [];

  const startEdit = (rule: RoutingRuleItem) => {
    setEditingRuleId(rule.id);
    setEditDraft({
      name: rule.name,
      category: rule.category || "",
      keyword: rule.keyword || "",
      min_confidence: rule.min_confidence.toFixed(2),
      target_queue: rule.target_queue.name,
      priority: String(rule.priority),
    });
    setActionError(null);
  };

  const saveEdit = () => {
    if (!editingRuleId || !editDraft) return;
    updateMutation.mutate({
      id: editingRuleId,
      payload: {
        name: editDraft.name.trim(),
        category: editDraft.category || undefined,
        clear_category: !editDraft.category,
        keyword: editDraft.keyword.trim() || undefined,
        clear_keyword: !editDraft.keyword.trim(),
        min_confidence: Math.min(1, Math.max(0, Number(editDraft.min_confidence) || 0)),
        target_queue: editDraft.target_queue,
        priority: Math.max(1, Number(editDraft.priority) || 1),
      },
    });
  };

  const movePriority = async (index: number, direction: -1 | 1) => {
    const swapIndex = index + direction;
    if (swapIndex < 0 || swapIndex >= rules.length) return;
    const current = rules[index];
    const neighbor = rules[swapIndex];
    const nextPriority = neighbor.priority;
    const neighborPriority =
      current.priority === neighbor.priority
        ? neighbor.priority + (direction === -1 ? 1 : -1)
        : current.priority;
    try {
      await updateRule(current.id, { priority: Math.max(1, nextPriority) });
      await updateRule(neighbor.id, { priority: Math.max(1, neighborPriority) });
      invalidateRules();
    } catch (err) {
      setActionError((err as Error).message);
    }
  };

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate({
      name: newRule.name.trim(),
      category: newRule.category || null,
      keyword: newRule.keyword.trim() || null,
      min_confidence: Math.min(1, Math.max(0, Number(newRule.min_confidence) || 0)),
      target_queue: newRule.target_queue,
      priority: Math.max(1, Number(newRule.priority) || 50),
      is_active: newRule.is_active,
    });
  };

  const handleRunTest = (e: React.FormEvent) => {
    e.preventDefault();
    const override =
      confidenceOverride.trim() === ""
        ? null
        : Math.min(1, Math.max(0, Number(confidenceOverride)));
    testMutation.mutate({
      subject: testSubject,
      body: testBody,
      confidence_override: Number.isNaN(override as number) ? null : override,
    });
  };

  return (
    <div className="space-y-6">
      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white px-6 py-4 shadow-sm">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-indigo-600" />
            <h1 className="text-lg font-semibold text-slate-900">
              Routing Rules &amp; Triage Thresholds
            </h1>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            Rules execute in ascending priority order. Tickets below{" "}
            <code className="font-mono">min_confidence</code> automatically route
            to <span className="font-semibold text-purple-700">triage</span> (except
            critical security escalations).
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-800"
        >
          <Plus className="h-3.5 w-3.5" />
          New Rule
        </button>
      </div>

      {actionError && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
          {actionError}
        </div>
      )}

      {/* Create Rule Form */}
      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl border border-blue-200 bg-blue-50/40 p-5 shadow-sm space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">
              Create Routing Rule
            </h2>
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded p-1 text-slate-400 hover:bg-white hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <input
              type="text"
              required
              placeholder="Rule name"
              value={newRule.name}
              onChange={(e) => setNewRule({ ...newRule, name: e.target.value })}
              className="lg:col-span-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
            />
            <select
              value={newRule.category}
              onChange={(e) => setNewRule({ ...newRule, category: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs focus:border-blue-500 focus:outline-none"
            >
              {CATEGORIES.map((c) => (
                <option key={c || "any"} value={c}>
                  {c ? c : "Any category"}
                </option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Keyword (optional)"
              value={newRule.keyword}
              onChange={(e) => setNewRule({ ...newRule, keyword: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
            />
            <select
              value={newRule.target_queue}
              onChange={(e) => setNewRule({ ...newRule, target_queue: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs focus:border-blue-500 focus:outline-none"
            >
              {QUEUES.map((q) => (
                <option key={q} value={q}>
                  → {q}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                title="Min confidence"
                value={newRule.min_confidence}
                onChange={(e) =>
                  setNewRule({ ...newRule, min_confidence: e.target.value })
                }
                className="w-1/2 rounded-lg border border-slate-300 bg-white px-2 py-2 font-mono text-xs"
              />
              <input
                type="number"
                min="1"
                max="1000"
                title="Priority"
                value={newRule.priority}
                onChange={(e) => setNewRule({ ...newRule, priority: e.target.value })}
                className="w-1/2 rounded-lg border border-slate-300 bg-white px-2 py-2 font-mono text-xs"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-4 py-1.5 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" />
              {createMutation.isPending ? "Saving..." : "Save Rule"}
            </button>
          </div>
        </form>
      )}

      {/* Rules Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Rule Name</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Keyword</th>
                <th className="px-4 py-3">Min Conf.</th>
                <th className="px-4 py-3">Target Queue</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rulesQuery.isLoading && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-slate-500">
                    Loading routing rules...
                  </td>
                </tr>
              )}
              {rules.map((rule, idx) => {
                const isEditing = editingRuleId === rule.id && editDraft;
                return (
                  <tr
                    key={rule.id}
                    className={`transition ${
                      rule.is_active ? "bg-white hover:bg-slate-50/70" : "bg-slate-50/70 opacity-65"
                    }`}
                  >
                    <td className="px-4 py-2.5">
                      {isEditing ? (
                        <input
                          type="number"
                          min="1"
                          max="1000"
                          value={editDraft.priority}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, priority: e.target.value })
                          }
                          className="w-16 rounded border border-slate-300 px-2 py-1 font-mono text-xs"
                        />
                      ) : (
                        <div className="flex items-center gap-1">
                          <span className="w-8 font-mono font-semibold text-slate-700">
                            {rule.priority}
                          </span>
                          <button
                            type="button"
                            disabled={idx === 0}
                            onClick={() => movePriority(idx, -1)}
                            title="Move up"
                            className="rounded p-0.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700 disabled:opacity-30"
                          >
                            <ArrowUp className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            disabled={idx === rules.length - 1}
                            onClick={() => movePriority(idx, 1)}
                            title="Move down"
                            className="rounded p-0.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700 disabled:opacity-30"
                          >
                            <ArrowDown className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </td>

                    <td className="px-4 py-2.5 font-medium text-slate-900">
                      {isEditing ? (
                        <input
                          type="text"
                          value={editDraft.name}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, name: e.target.value })
                          }
                          className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                        />
                      ) : (
                        rule.name
                      )}
                    </td>

                    <td className="px-4 py-2.5 capitalize text-slate-700">
                      {isEditing ? (
                        <select
                          value={editDraft.category}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, category: e.target.value })
                          }
                          className="rounded border border-slate-300 px-2 py-1 text-xs"
                        >
                          {CATEGORIES.map((c) => (
                            <option key={c || "any"} value={c}>
                              {c ? c : "Any"}
                            </option>
                          ))}
                        </select>
                      ) : (
                        rule.category || <span className="text-slate-400">any</span>
                      )}
                    </td>

                    <td className="indic-text px-4 py-2.5 font-mono text-[11px] text-slate-700">
                      {isEditing ? (
                        <input
                          type="text"
                          value={editDraft.keyword}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, keyword: e.target.value })
                          }
                          className="indic-text w-28 rounded border border-slate-300 px-2 py-1 font-mono text-xs"
                        />
                      ) : (
                        rule.keyword || <span className="text-slate-400">—</span>
                      )}
                    </td>

                    <td className="px-4 py-2.5 font-mono font-semibold text-slate-800">
                      {isEditing ? (
                        <input
                          type="number"
                          step="0.05"
                          min="0"
                          max="1"
                          value={editDraft.min_confidence}
                          onChange={(e) =>
                            setEditDraft({
                              ...editDraft,
                              min_confidence: e.target.value,
                            })
                          }
                          className="w-16 rounded border border-slate-300 px-2 py-1 font-mono text-xs"
                        />
                      ) : (
                        `${Math.round(rule.min_confidence * 100)}%`
                      )}
                    </td>

                    <td className="px-4 py-2.5">
                      {isEditing ? (
                        <select
                          value={editDraft.target_queue}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, target_queue: e.target.value })
                          }
                          className="rounded border border-slate-300 px-2 py-1 text-xs"
                        >
                          {QUEUES.map((q) => (
                            <option key={q} value={q}>
                              {q}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <span
                          className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-semibold ${
                            QUEUE_META[rule.target_queue.name]?.badgeClass || ""
                          }`}
                        >
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              QUEUE_META[rule.target_queue.name]?.dotClass ||
                              "bg-slate-400"
                            }`}
                          />
                          {QUEUE_META[rule.target_queue.name]?.label ||
                            rule.target_queue.name}
                        </span>
                      )}
                    </td>

                    <td className="px-4 py-2.5">
                      <button
                        type="button"
                        onClick={() =>
                          updateMutation.mutate({
                            id: rule.id,
                            payload: { is_active: !rule.is_active },
                          })
                        }
                        className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition ${
                          rule.is_active
                            ? "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                            : "border-slate-300 bg-slate-100 text-slate-600 hover:bg-slate-200"
                        }`}
                      >
                        {rule.is_active ? "Active" : "Inactive"}
                      </button>
                    </td>

                    <td className="px-4 py-2.5 text-right">
                      {isEditing ? (
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={saveEdit}
                            className="inline-flex items-center gap-1 rounded bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-800"
                          >
                            <Save className="h-3 w-3" />
                            Save
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingRuleId(null);
                              setEditDraft(null);
                            }}
                            className="rounded border border-slate-300 px-2 py-1 text-[11px] text-slate-600 hover:bg-slate-100"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => startEdit(rule)}
                            title="Edit rule"
                            className="rounded p-1.5 text-slate-400 hover:bg-slate-100 hover:text-blue-700"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              if (confirm(`Delete routing rule '${rule.name}'?`)) {
                                deleteMutation.mutate(rule.id);
                              }
                            }}
                            title="Delete rule"
                            className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Live Routing Tester */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
          <FlaskConical className="h-4 w-4 text-blue-700" />
          <h2 className="text-sm font-semibold text-slate-900">
            Test Active Routing Rules &amp; Confidence Threshold
          </h2>
        </div>

        <form onSubmit={handleRunTest} className="mt-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_180px]">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">
                Sample Subject
              </label>
              <input
                type="text"
                required
                value={testSubject}
                onChange={(e) => setTestSubject(e.target.value)}
                className="indic-text w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">
                Confidence Override (0–1)
              </label>
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                placeholder="Auto"
                value={confidenceOverride}
                onChange={(e) => setConfidenceOverride(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Sample Body
            </label>
            <textarea
              rows={3}
              required
              value={testBody}
              onChange={(e) => setTestBody(e.target.value)}
              className="indic-text w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={testMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
            >
              <FlaskConical className="h-3.5 w-3.5" />
              {testMutation.isPending ? "Testing..." : "Simulate Routing"}
            </button>
          </div>
        </form>

        {testResult && (
          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded border px-2 py-0.5 font-semibold ${
                  QUEUE_META[testResult.target_queue]?.badgeClass || ""
                }`}
              >
                → Queue: {QUEUE_META[testResult.target_queue]?.label || testResult.target_queue}
              </span>
              <span
                className={`rounded border px-2 py-0.5 font-medium ${
                  LANGUAGE_META[testResult.language]?.badgeClass || ""
                }`}
              >
                {LANGUAGE_META[testResult.language]?.label || testResult.language} ({testResult.script})
              </span>
              <span className="rounded bg-white border border-slate-200 px-2 py-0.5 capitalize font-medium text-slate-700">
                {testResult.category}
              </span>
              <span
                className={`rounded border px-2 py-0.5 font-semibold ${
                  URGENCY_META[testResult.urgency]?.badgeClass || ""
                }`}
              >
                {URGENCY_META[testResult.urgency]?.label || testResult.urgency}
              </span>
              <span className="font-mono font-bold text-slate-800">
                Confidence: {Math.round(testResult.confidence * 100)}%
              </span>
            </div>
            <p className="mt-2 text-slate-600">
              <span className="font-semibold text-slate-800">Reason:</span>{" "}
              {testResult.routing_reason}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
