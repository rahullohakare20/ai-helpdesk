import { useCallback, useEffect, useState } from "react";
import type { Api, Decision, Ticket } from "./api";
import { STATUS_TEXT } from "./api";
import TicketView from "./TicketView";
import { useAction } from "./useAction";

type Props = { api: Api; onRefused: (message: string) => void };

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
export default function AllTickets({ api, onRefused }: Props) {
  const [tickets, setTickets] = useState<Ticket[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [history, setHistory] = useState<Decision[]>([]);
  const { busy, error, run } = useAction(onRefused);

  const load = useCallback(() => run(async () => setTickets(await api.all())), [api, run]);

  useEffect(() => {
    load();
  }, [load]);

  const ticket = tickets?.find((t) => t.id === selected) ?? tickets?.[0];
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
        {tickets?.length === 0 && <p>No tickets yet.</p>}
        <ul>
          {tickets?.map((t) => (
            <li key={t.id}>
              <button
                className={t.id === ticket?.id ? "row on" : "row"}
                onClick={() => setSelected(t.id)}
              >
                <strong>
                  #{t.id} {t.subject || t.body.slice(0, 50)}
                </strong>
                <small>{STATUS_TEXT[t.status]}</small>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      <section className="card">
        {error && <p className="error">{error}</p>}
        {ticket ? (
          <>
            <TicketView ticket={ticket} />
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
