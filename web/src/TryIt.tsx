import { useEffect, useState, type FormEvent } from "react";
import { ApiError, type Api, type Ticket } from "./api";
import TicketView from "./TicketView";
import { useAction } from "./useAction";

type Props = {
  api: Api;
  onRefused: (message: string) => void;
  ticketId: number | null;
  onTicket: (id: number | null) => void;
};

const EVERY_MS = 3000;

/** Plays the customer, so the whole flow can be shown without an email system. */
export default function TryIt({ api, onRefused, ticketId, onTicket }: Props) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [answer, setAnswer] = useState("");
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [round, setRound] = useState(0); // restarts the checking after an answer
  const { busy, error, run } = useAction(onRefused);

  // keep asking until there is something for the customer
  useEffect(() => {
    if (ticketId === null) return;
    let stopped = false;
    let timer: number | undefined;

    async function check() {
      try {
        const latest = await api.get(ticketId!);
        if (stopped) return;
        setTicket(latest);
        if (["waiting_customer", "replied", "closed"].includes(latest.status)) return;
      } catch (problem) {
        if (stopped) return;
        if (problem instanceof ApiError && problem.status === 401) {
          onRefused(problem.message);
          return;
        }
      }
      timer = window.setTimeout(check, EVERY_MS);
    }

    check();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [api, ticketId, round, onRefused]);

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      setTicket(null);
      onTicket(null);
      const saved = await api.submit(subject, body);
      setTicket(saved);
      onTicket(saved.id);
    });
  }

  function reply(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      setTicket(await api.customerReply(ticket!.id, answer));
      setAnswer("");
      setRound((n) => n + 1);
    });
  }

  return (
    <main className="split">
      <form className="card" onSubmit={submit}>
        <h2>New ticket</h2>
        <label>
          Subject
          <input maxLength={300} value={subject} onChange={(e) => setSubject(e.target.value)} />
        </label>
        <label>
          Message
          <textarea
            rows={8}
            required
            maxLength={5000}
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
        </label>
        <button className="primary" disabled={busy || !body.trim()}>
          {busy ? "Working…" : "Send as customer"}
        </button>
        <p className="hint">The same text again returns the same ticket.</p>
      </form>
      <section className="card">
        {error && <p className="error">{error}</p>}
        {!ticket && <p>{busy ? "Working…" : "The result appears here."}</p>}
        {ticket && (
          <>
            <h2>What the customer sees</h2>
            <p className="message sent">{customerSees(ticket)}</p>
            {ticket.status === "waiting_customer" && (
              <form onSubmit={reply}>
                <label>
                  Customer's answer
                  <textarea
                    rows={3}
                    required
                    maxLength={3000}
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                  />
                </label>
                <button className="primary" disabled={busy || !answer.trim()}>
                  Answer
                </button>
              </form>
            )}
            <hr />
            <p className="hint">Behind the scenes</p>
            <TicketView ticket={ticket} />
          </>
        )}
      </section>
    </main>
  );
}

function customerSees(ticket: Ticket): string {
  if (ticket.status === "waiting_customer" || ticket.status === "replied") {
    return ticket.final_reply ?? "";
  }
  if (ticket.status === "closed") return "This ticket was closed without a reply.";
  return "We received your ticket. A reply will appear here.";
}
