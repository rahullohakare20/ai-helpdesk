import { useCallback, useEffect, useState } from "react";
import type { Api, Ticket } from "./api";
import { STATUS_TEXT, TEAMS } from "./api";
import DepartmentList from "./DepartmentList";
import { byDepartment } from "./queues";
import TicketView from "./TicketView";
import { useAction } from "./useAction";

type Props = { api: Api; onRefused: (message: string) => void };

const CHECK_EVERY_MS = 10_000;
// after this long we stop asking, so a forgotten tab lets the server sleep
const STOP_AFTER_MS = 5 * 60_000;

export default function Reviews({ api, onRefused, start }: Props & { start: number | null }) {
  const [tickets, setTickets] = useState<Ticket[] | null>(null);
  const [selected, setSelected] = useState<number | null>(start);
  const [department, setDepartment] = useState(""); // "": all of them
  const [round, setRound] = useState(0); // Refresh restarts the checking
  const { busy, error, run } = useAction(onRefused);

  const load = useCallback(
    () => run(async () => setTickets(await api.queue())),
    [api, run],
  );

  useEffect(() => {
    load();
    const started = Date.now();
    const timer = window.setInterval(() => {
      if (Date.now() - started > STOP_AFTER_MS) return window.clearInterval(timer);
      if (document.visibilityState === "visible") {
        api.queue().then(setTickets).catch(() => {});
      }
    }, CHECK_EVERY_MS);
    return () => window.clearInterval(timer);
  }, [api, load, round]);

  const groups = byDepartment(tickets ?? []);
  const visible = groups
    .filter((group) => !department || group.name === department)
    .flatMap((group) => group.list);
  const ticket = visible.find((t) => t.id === selected) ?? visible[0];

  // stay on this ticket when newer ones arrive, or typed text would be lost
  useEffect(() => {
    if (ticket && ticket.id !== selected) setSelected(ticket.id);
  }, [ticket, selected]);

  return (
    <main className="split">
      <aside className="card">
        <button onClick={() => setRound((n) => n + 1)} disabled={busy}>
          Refresh
        </button>
        {tickets && visible.length === 0 && <p>Nothing is waiting.</p>}
        <DepartmentList
          queues={groups}
          department={department}
          onDepartment={setDepartment}
          selected={ticket?.id}
          onSelect={setSelected}
          detail={(t) => `${STATUS_TEXT[t.status]} · ${t.priority ?? "no priority"}`}
        />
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
