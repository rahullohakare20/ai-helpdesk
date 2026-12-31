import { useCallback, useEffect, useState } from "react";
import type { Api, Ticket } from "./api";
import { STATUS_TEXT, TEAMS } from "./api";
import TicketView from "./TicketView";
import { useAction } from "./useAction";

type Props = { api: Api; onRefused: (message: string) => void };

export default function Reviews({ api, onRefused }: Props) {
  const [tickets, setTickets] = useState<Ticket[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const { busy, error, run } = useAction(onRefused);

  const load = useCallback(
    () => run(async () => setTickets(await api.queue())),
    [api, run],
  );

  useEffect(() => {
    load();
  }, [load]);

  const ticket = tickets?.find((t) => t.id === selected) ?? tickets?.[0];

  return (
    <main className="split">
      <aside className="card">
        <button onClick={load} disabled={busy}>
          Refresh
        </button>
        {tickets?.length === 0 && <p>Nothing is waiting.</p>}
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
                <small>
                  {STATUS_TEXT[t.status]} · {t.priority ?? "no priority"}
                </small>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      <section className="card">
        {error && <p className="error">{error}</p>}
        {ticket ? (
          // key: a different ticket gets fresh text boxes
          <Decision
            key={ticket.id + ticket.status}
            ticket={ticket}
            api={api}
            onRefused={onRefused}
            onDone={load}
          />
        ) : (
          <p>{tickets ? "No ticket selected." : "Loading…"}</p>
        )}
      </section>
    </main>
  );
}

function Decision({ ticket, api, onRefused, onDone }: Props & { ticket: Ticket; onDone: () => void }) {
  // a rejected or missing draft is never pre-filled
  const hasDraft = ticket.status === "waiting_review";
  const [reply, setReply] = useState(hasDraft ? (ticket.draft_reply ?? "") : "");
  const [team, setTeam] = useState("");
  const [note, setNote] = useState("");
  const { busy, error, run } = useAction(onRefused);

  const send = () =>
    run(async () => {
      await api.approve(ticket.id, reply, team);
      onDone();
    });

  const dismiss = () =>
    run(async () => {
      await api.close(ticket.id, note.trim());
      onDone();
    });

  const reject = () =>
    run(async () => {
      await api.reject(ticket.id, note.trim());
      onDone();
    });

  return (
    <>
      <TicketView ticket={ticket} />
      <label>
        {hasDraft ? "Draft reply (edit if needed)" : "Your reply"}
        <textarea rows={8} maxLength={5000} value={reply} onChange={(e) => setReply(e.target.value)} />
      </label>
      <label>
        Team
        <select value={team} onChange={(e) => setTeam(e.target.value)}>
          <option value="">Keep: {ticket.team ?? "none"}</option>
          {TEAMS.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      {error && <p className="error">{error}</p>}
      <button className="primary" onClick={send} disabled={busy || !reply.trim()}>
        {hasDraft && reply === ticket.draft_reply ? "Approve and send" : "Send reply"}
      </button>
      <div className="reject">
        <input
          placeholder={hasDraft ? "Why reject or close?" : "Why close without a reply?"}
          maxLength={500}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        {hasDraft && (
          <button onClick={reject} disabled={busy || note.trim().length < 3}>
            Reject draft
          </button>
        )}
        <button onClick={dismiss} disabled={busy || note.trim().length < 3}>
          Close without reply
        </button>
      </div>
    </>
  );
}
