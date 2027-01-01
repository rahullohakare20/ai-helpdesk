import type { FormEvent } from "react";

type Props = { title: string; label: string; error: string; onEnter: (value: string) => void };

export default function SignIn({ title, label, error, onEnter }: Props) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onEnter(String(new FormData(event.currentTarget).get("secret")).trim());
  }

  return (
    <form className="signin card" onSubmit={submit}>
      <h1>{title}</h1>
      <label>
        {label}
        <input name="secret" type="password" required autoFocus />
      </label>
      {error && <p className="error">{error}</p>}
      <button>Sign in</button>
    </form>
  );
}
