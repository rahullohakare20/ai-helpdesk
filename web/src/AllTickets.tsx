import { useCallback, useEffect, useState } from "react";
import type { Api, Decision, Ticket } from "./api";
import { STATUS_TEXT } from "./api";
import DepartmentList from "./DepartmentList";
import { byDepartment } from "./queues";
import TicketView from "./TicketView";
import { useAction } from "./useAction";

type Props = {
  api: Api;
  onRefused: (message: string) => void;
  onAnswer: (id: number) => void;
};

const WHAT: Record<string, string> = {
  auto_sent: "System sent the reply",
  approved: "Agent approved the draft",
  edited: "Agent edited the draft and sent it",
  written: "Agent wrote the reply",
  rejected: "Agent rejected the draft",
  closed: "Agent closed it without a reply",
  customer_replied: "Customer answered",
};

/** Every ticket, what was sent, and who decided it. */
export default function AllTickets({ api, onRefused, onAnswer }: Props) {
  const [tickets, setTickets] = useState<Ticket[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [history, setHistory] = useState<Decision[]>([]);
  const [search, setSearch] = useState("");
  const [share, setShare] = useState({ sent_by_ai: 0, total: 0 });
  const [department, setDepartment] = useState("");
  const { busy, error, run } = useAction(onRefused);

  const load = useCallback(
    () =>
      run(async () => {
        setTickets(await api.all());
        setShare(await api.aiShare());
      }),
    [api, run],
  );

  useEffect(() => {
    load();
  }, [load]);

  const wanted = search.replace("#", "").trim();
  const shown = tickets?.filter((t) => String(t.id).startsWith(wanted));
  const groups = byDepartment(shown ?? []);
  // a search looks in every department
  const chosen = wanted ? "" : department;
  const visible = groups
    .filter((group) => !chosen || group.name === chosen)
    .flatMap((group) => group.list);
  const ticket = visible.find((t) => t.id === selected) ?? visible[0];
  const id = ticket?.id;

  useEffect(() => {
    let outdated = false; // a slow answer for the previous ticket is ignored
    setHistory([]);
    if (id !== undefined) {
      run(async () => {
        const lines = await api.history(id);
        if (!outdated) setHistory(lines);
      });
    }
    return () => {
      outdated = true;
    };
  }, [api, id, tickets, run]);

  return (
    <main className="split">
      <aside className="card">
        <button onClick={load} disabled={busy}>
          Refresh
        </button>
        {share.total > 0 && (
          <p className="share">
            Sent by AI: <strong>{share.sent_by_ai}</strong> of {share.total} tickets
          </p>
        )}
        <label>
          Search by ticket number
          <input inputMode="numeric" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        {shown?.length === 0 && <p>{wanted ? "No match." : "No tickets yet."}</p>}
        <DepartmentList
          queues={groups}
          department={chosen}
          onDepartment={setDepartment}
          selected={ticket?.id}
          onSelect={setSelected}
          detail={(t) => STATUS_TEXT[t.status]}
        />
      </aside>
      <section className="card">
        {error && <p className="error">{error}</p>}
        {ticket ? (
          <>
            <TicketView ticket={ticket} />
            {(ticket.status === "waiting_review" || ticket.status === "needs_reply") && (
              <button className="primary" onClick={() => onAnswer(ticket.id)}>
                Answer this ticket
              </button>
            )}
            {ticket.final_reply && <p className="message sent">{ticket.final_reply}</p>}
            <h2>History</h2>
            {history.length === 0 && <p className="hint">No decisions yet.</p>}
            <ol>
              {history.map((d, i) => (
                <li key={i}>
                  <strong>{WHAT[d.action] ?? d.action}</strong>
                  {d.created_at && <small> · {new Date(d.created_at).toLocaleString()}</small>}
                  {d.reply && <p className="message">{d.reply}</p>}
                  {d.note && <p className="hint">Note: {d.note}</p>}
                </li>
              ))}
            </ol>
          </>
        ) : (
          <p>{tickets ? "No ticket selected." : "Loading…"}</p>
        )}
      </section>
    </main>
  );
}
