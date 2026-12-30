import { useState, type FormEvent } from "react";
import type { Api, Ticket } from "./api";
import TicketView from "./TicketView";
import { useAction } from "./useAction";

type Props = { api: Api; onRefused: (message: string) => void };

/** Plays the customer, so the whole flow can be shown without an email system. */
export default function TryIt({ api, onRefused }: Props) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [answer, setAnswer] = useState("");
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const { busy, error, run } = useAction(onRefused);

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      setTicket(null);
      setTicket(await api.submit(subject, body));
    });
  }

  function reply(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      setTicket(await api.customerReply(ticket!.id, answer));
      setAnswer("");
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
            <TicketView ticket={ticket} />
            {ticket.status === "waiting_customer" ? (
              <form onSubmit={reply}>
                <p className="message sent">{ticket.final_reply}</p>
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
            ) : (
              <p className="hint">A person handles this one in the review queue.</p>
            )}
          </>
        )}
      </section>
    </main>
  );
}
