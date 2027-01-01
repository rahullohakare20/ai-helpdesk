import { useCallback, useMemo, useState } from "react";
import AllTickets from "./AllTickets";
import { createApi } from "./api";
import Reviews from "./Reviews";
import SignIn from "./SignIn";

// sessionStorage: the key is forgotten when the tab is closed
const SAVED = "helpdesk-key";

export default function App() {
  const [key, setKey] = useState(() => sessionStorage.getItem(SAVED) ?? "");
  const [tab, setTab] = useState<"reviews" | "all">("reviews");
  const [answering, setAnswering] = useState<number | null>(null);
  const [refused, setRefused] = useState("");
  const api = useMemo(() => createApi(key), [key]);

  const signOut = useCallback((message = "") => {
    sessionStorage.removeItem(SAVED);
    setRefused(message);
    setKey("");
  }, []);

  if (!key) {
    return (
      <SignIn
        title="Helpdesk Copilot"
        label="API key"
        error={refused}
        onEnter={(typed) => {
          sessionStorage.setItem(SAVED, typed);
          setRefused("");
          setKey(typed);
        }}
      />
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
          <button onClick={() => signOut()}>Sign out</button>
        </nav>
      </header>
      {tab === "reviews" && <Reviews api={api} onRefused={signOut} start={answering} />}
      {tab === "all" && (
        <AllTickets
          api={api}
          onRefused={signOut}
          onAnswer={(id) => {
            setAnswering(id);
            setTab("reviews");
          }}
        />
      )}
    </>
  );
}
