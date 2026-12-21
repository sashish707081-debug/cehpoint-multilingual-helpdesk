import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Globe2, Inbox, PlusCircle, Upload } from "lucide-react";
import { fetchHealth } from "./api";
import { ImportModal } from "./components/ImportModal";
import { PublicSubmitView } from "./components/PublicSubmitView";
import { QueueInboxView } from "./components/QueueInboxView";
import { TicketDrawer } from "./components/TicketDrawer";

type ActiveTab = "inbox" | "submit";

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("inbox");
  const [selectedTicketNumber, setSelectedTicketNumber] = useState<string | null>(
    null
  );
  const [importOpen, setImportOpen] = useState(false);

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    refetchInterval: 30000,
  });

  const handleOpenTicketInInbox = (ticketNumber: string) => {
    setActiveTab("inbox");
    setSelectedTicketNumber(ticketNumber);
  };

  return (
    <div className="min-h-screen bg-[#F6F7F9] text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-700 text-white shadow-sm">
              <Globe2 className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-tight text-slate-900">
                  Cehpoint Multilingual Helpdesk
                </span>
                <span className="hidden rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-600 sm:inline">
                  v0.1.0
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    healthQuery.isSuccess
                      ? "bg-emerald-500"
                      : healthQuery.isError
                        ? "bg-red-500"
                        : "bg-amber-400"
                  }`}
                />
                {healthQuery.isSuccess
                  ? `API connected · ${healthQuery.data.ticket_count} tickets`
                  : healthQuery.isError
                    ? "API unreachable"
                    : "Connecting to API..."}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <nav className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => setActiveTab("inbox")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  activeTab === "inbox"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <Inbox className="h-3.5 w-3.5" />
                Queue Inbox
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("submit")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  activeTab === "submit"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <PlusCircle className="h-3.5 w-3.5" />
                Submit Ticket
              </button>
            </nav>

            <button
              type="button"
              onClick={() => setImportOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"
            >
              <Upload className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Import JSON</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {activeTab === "inbox" ? (
          <QueueInboxView onSelectTicket={setSelectedTicketNumber} />
        ) : (
          <PublicSubmitView onOpenTicketInInbox={handleOpenTicketInInbox} />
        )}
      </main>

      <TicketDrawer
        ticketNumber={selectedTicketNumber}
        onClose={() => setSelectedTicketNumber(null)}
      />

      <ImportModal open={importOpen} onClose={() => setImportOpen(false)} />
    </div>
  );
}
