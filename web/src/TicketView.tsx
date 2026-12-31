import { STATUS_TEXT, type Ticket } from "./api";

/** What the customer wrote and why the system did what it did. */
export default function TicketView({ ticket }: { ticket: Ticket }) {
  return (
    <>
      <h2>
        #{ticket.id} {ticket.subject || "(no subject)"}
      </h2>
      <p className="tags">
        <span>{STATUS_TEXT[ticket.status]}</span>
        {ticket.priority && <span>{ticket.priority} priority</span>}
        {ticket.team && <span>{ticket.team}</span>}
      </p>
      <p className="message">{ticket.body}</p>
      <dl>
        <dt>Why</dt>
        <dd>{ticket.reason}</dd>
        <dt>Steps</dt>
        <dd>{ticket.path.join(" → ") || "not started"}</dd>
        {ticket.article_ids.length > 0 && (
          <>
            <dt>Help articles</dt>
            <dd>{ticket.article_ids.join(", ")}</dd>
          </>
        )}
      </dl>
    </>
  );
}
