import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { createCustomerApi, customerId, type CustomerApi, type MyTicket } from "./customerApi";
import SignIn from "./SignIn";
import { useAction } from "./useAction";

const SAVED = "helpdesk-demo-code";
const CHECK_EVERY_MS = 10_000;
// after this long we stop asking, so a forgotten tab lets the server sleep
const STOP_AFTER_MS = 5 * 60_000;

const STATE_TEXT: Record<MyTicket["state"], string> = {
  waiting: "We are working on it",
  your_turn: "Waiting for your answer",
  answered: "Answered",
  closed: "Closed",
};

export default function Customer() {
  const [code, setCode] = useState(() => sessionStorage.getItem(SAVED) ?? "");
  const [refused, setRefused] = useState("");
  const [customer] = useState(customerId);
  const api = useMemo(() => createCustomerApi(code, customer), [code, customer]);

  const signOut = useCallback((message = "") => {
    sessionStorage.removeItem(SAVED);
    setRefused(message);
    setCode("");
  }, []);

  if (!code) {
    return (
      <SignIn
        title="Customer support"
        label="Demo code"
        error={refused}
        onEnter={(typed) => {
          sessionStorage.setItem(SAVED, typed);
          setRefused("");
          setCode(typed);
        }}
      />
    );
  }

  return (
    <>
      <header>
        <h1>Customer support</h1>
        <nav>
          <button onClick={() => signOut()}>Sign out</button>
        </nav>
      </header>
      <MyTickets api={api} onRefused={signOut} />
    </>
  );
}

function MyTickets({ api, onRefused }: { api: CustomerApi; onRefused: (m: string) => void }) {
  const [tickets, setTickets] = useState<MyTicket[]>([]);
  const [selected, setSelected] = useState<number | null>(null); // null: new ticket
  const [ticket, setTicket] = useState<MyTicket | null>(null);
  const [search, setSearch] = useState("");
  const [text, setText] = useState("");
  const [round, setRound] = useState(0); // restarts the checking
  const { busy, error, run } = useAction(onRefused);

  const load = useCallback(async () => {
    setTickets(await api.list());
    setTicket(selected === null ? null : await api.get(selected));
  }, [api, selected]);

  useEffect(() => {
    run(load);
    const started = Date.now();
    const timer = window.setInterval(() => {
      if (Date.now() - started > STOP_AFTER_MS) return window.clearInterval(timer);
      // a hidden tab asks nothing
      if (document.visibilityState === "visible") load().catch(() => {});
    }, CHECK_EVERY_MS);
    return () => window.clearInterval(timer);
  }, [load, run, round]);

  function open(id: number | null) {
    setSelected(id);
    setTicket(null);
    setText("");
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const saved =
        selected === null ? await api.send(text) : await api.reply(selected, text);
      setText("");
      setSelected(saved.id);
      setTicket(saved);
      setTickets(await api.list());
      setRound((n) => n + 1);
    });
  }

  const shown = tickets.filter((t) => String(t.id).startsWith(search.replace("#", "").trim()));
  const canWrite =
    selected === null || ticket?.state === "your_turn" || ticket?.state === "answered";

  return (
    <main className="split">
      <aside className="card">
        <button className="primary" onClick={() => open(null)}>
          New ticket
        </button>{" "}
        <button onClick={() => setRound((n) => n + 1)} disabled={busy}>
          Refresh
        </button>
        <label>
          Search by ticket number
          <input inputMode="numeric" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        {shown.length === 0 && <p className="hint">{search ? "No match." : "No tickets yet."}</p>}
        <ul>
          {shown.map((t) => (
            <li key={t.id}>
              <button className={t.id === selected ? "row on" : "row"} onClick={() => open(t.id)}>
                <strong>
                  #{t.id} {t.preview}
                </strong>
                <small>{STATE_TEXT[t.state]}</small>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      <section className="card">
        <h2>
          {selected === null
            ? "How can we help?"
            : `Ticket #${selected}${ticket ? ` · ${STATE_TEXT[ticket.state]}` : ""}`}
        </h2>
        {ticket?.messages.map((line, i) => (
          <div key={i} className={`message ${line.sender === "support" ? "sent" : ""}`}>
            <small>
              {line.sender === "you" ? "You" : "Support"}
              {line.at && ` · ${new Date(line.at).toLocaleString()}`}
            </small>
            <div>{line.text}</div>
          </div>
        ))}
        {error && <p className="error">{error}</p>}
        {canWrite && (
          <form onSubmit={submit}>
            <label>
              {selected === null ? "Your message" : "Your reply"}
              <textarea
                rows={5}
                required
                maxLength={2000}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
            </label>
            <button className="primary" disabled={busy || !text.trim()}>
              {busy ? "Sending…" : "Send"}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
