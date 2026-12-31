import { useCallback, useMemo, useState, type FormEvent } from "react";
import AllTickets from "./AllTickets";
import { createApi } from "./api";
import Reviews from "./Reviews";
import TryIt from "./TryIt";

// sessionStorage: the key is forgotten when the tab is closed
const SAVED = "helpdesk-key";

export default function App() {
  const [key, setKey] = useState(() => sessionStorage.getItem(SAVED) ?? "");
  const [tab, setTab] = useState<"reviews" | "all" | "try">("reviews");
  // kept here, so the customer view survives a visit to another tab
  const [tryId, setTryId] = useState<number | null>(null);
  const [refused, setRefused] = useState("");
  const api = useMemo(() => createApi(key), [key]);

  function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = String(new FormData(event.currentTarget).get("key")).trim();
    sessionStorage.setItem(SAVED, typed);
    setRefused("");
    setKey(typed);
  }

  const signOut = useCallback((message = "") => {
    sessionStorage.removeItem(SAVED);
    setRefused(message);
    setKey("");
    setTryId(null);
  }, []);

  if (!key) {
    return (
      <form className="signin card" onSubmit={signIn}>
        <h1>Helpdesk Copilot</h1>
        <label>
          API key
          <input name="key" type="password" required autoFocus />
        </label>
        {refused && <p className="error">{refused}</p>}
        <button>Sign in</button>
      </form>
    );
  }

  return (
    <>
      <header>
        <h1>Helpdesk Copilot</h1>
        <nav>
          <button className={tab === "reviews" ? "on" : ""} onClick={() => setTab("reviews")}>
            Review queue
          </button>
          <button className={tab === "all" ? "on" : ""} onClick={() => setTab("all")}>
            All tickets
          </button>
          <button className={tab === "try" ? "on" : ""} onClick={() => setTab("try")}>
            Try a ticket
          </button>
          <button onClick={() => signOut()}>Sign out</button>
        </nav>
      </header>
      {tab === "reviews" && <Reviews api={api} onRefused={signOut} />}
      {tab === "all" && <AllTickets api={api} onRefused={signOut} />}
      {tab === "try" && (
        <TryIt api={api} onRefused={signOut} ticketId={tryId} onTicket={setTryId} />
      )}
    </>
  );
}
