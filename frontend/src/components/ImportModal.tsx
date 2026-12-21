import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileJson, Upload, X } from "lucide-react";
import { importTicketsJson } from "../api";

interface ImportModalProps {
  open: boolean;
  onClose: () => void;
}

const SAMPLE_IMPORT_JSON = JSON.stringify(
  {
    tickets: [
      {
        from_name: "Arjun Bose",
        from_email: "arjun.bose@example.in",
        subject: "URGENT: Ransomware files encrypted on office server",
        body: "All PDF files on our finance server were encrypted with a ransom note asking for Bitcoin. Please help immediately!",
      },
      {
        from_name: "सौरभ वर्मा",
        from_email: "saurabh.verma@example.in",
        subject: "इनवॉइस के लिए दो बार पैसे कट गए",
        body: "मेरे कार्ड से एक ही बिल के लिए दो बार भुगतान कट गया है। कृपया रिफंड जारी करें।",
      },
      {
        from_name: "Priya Das",
        from_email: "priya.das@example.in",
        subject: "Login hocche na, OTP asche na",
        body: "Amar account e login korte parchi na, SMS OTP 10 minute pore o asche na.",
      },
    ],
  },
  null,
  2
);

export function ImportModal({ open, onClose }: ImportModalProps) {
  const [rawJson, setRawJson] = useState(SAMPLE_IMPORT_JSON);
  const [parseError, setParseError] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: (payload: unknown) => importTicketsJson(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      queryClient.invalidateQueries({ queryKey: ["queues"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  if (!open) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setParseError(null);
    mutation.reset();
    let parsed: unknown;
    try {
      parsed = JSON.parse(rawJson);
    } catch (err) {
      setParseError(`Invalid JSON: ${(err as Error).message}`);
      return;
    }
    mutation.mutate(parsed);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-slate-900/35 backdrop-blur-[1px]"
        onClick={onClose}
      />
      <div className="relative z-10 w-full max-w-2xl rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
              <FileJson className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Import Email JSON Tickets
              </h2>
              <p className="text-xs text-slate-500">
                POST /api/tickets/import · accepts single object, array, or{" "}
                <code className="font-mono">{"{ tickets: [...] }"}</code>
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          <div className="flex items-center justify-between">
            <label
              htmlFor="import-json-input"
              className="text-xs font-medium text-slate-700"
            >
              Email-style JSON payload
            </label>
            <button
              type="button"
              onClick={() => {
                setRawJson(SAMPLE_IMPORT_JSON);
                setParseError(null);
              }}
              className="text-xs font-medium text-blue-700 hover:underline"
            >
              Load multilingual sample
            </button>
          </div>
          <textarea
            id="import-json-input"
            value={rawJson}
            onChange={(e) => setRawJson(e.target.value)}
            rows={12}
            className="indic-text w-full rounded-xl border border-slate-300 bg-slate-50 p-3 font-mono text-xs text-slate-800 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            spellCheck={false}
          />

          {parseError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {parseError}
            </div>
          )}

          {mutation.isError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {(mutation.error as Error).message}
            </div>
          )}

          {mutation.isSuccess && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              <div className="flex items-center gap-1.5 font-semibold">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Imported {mutation.data.imported} ticket(s) (skipped{" "}
                {mutation.data.skipped} duplicate(s))
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {mutation.data.tickets.map((t) => (
                  <span
                    key={t.ticket_number}
                    className="rounded border border-emerald-300 bg-white px-2 py-0.5 font-mono text-[11px] font-medium text-emerald-800"
                  >
                    {t.ticket_number} → {t.queue.name} ({t.language})
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-800 disabled:opacity-60"
            >
              <Upload className="h-3.5 w-3.5" />
              {mutation.isPending ? "Importing..." : "Import Tickets"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
