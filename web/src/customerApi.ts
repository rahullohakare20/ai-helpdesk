import { ApiError } from "./api";

export type Line = { sender: "you" | "support"; text: string; at: string | null };

export type MyTicket = {
  id: number;
  state: "waiting" | "your_turn" | "answered" | "closed";
  preview: string;
  created_at: string | null;
  messages: Line[];
};

/** A random ID for this browser. It is what keeps your tickets yours. */
export function customerId(): string {
  const name = "helpdesk-customer";
  try {
    const saved = localStorage.getItem(name);
    if (saved) return saved;
    const fresh = crypto.randomUUID();
    localStorage.setItem(name, fresh);
    return fresh;
  } catch {
    return crypto.randomUUID(); // storage blocked: the list lasts until reload
  }
}

export function createCustomerApi(code: string, customer: string) {
  async function call<T>(path: string, body?: object): Promise<T> {
    const response = await fetch(`/customer/api${path}`, {
      method: body ? "POST" : "GET",
      headers: {
        "X-Demo-Code": code,
        "X-Customer-Id": customer,
        "Content-Type": "application/json",
      },
      body: body && JSON.stringify(body),
    });
    if (!response.ok) {
      const problem = await response.json().catch(() => null);
      const detail =
        typeof problem?.detail === "string"
          ? problem.detail
          : `Request failed (${response.status})`;
      throw new ApiError(response.status, detail);
    }
    return response.json() as Promise<T>;
  }

  return {
    list: () => call<MyTicket[]>("/tickets"),
    get: (id: number) => call<MyTicket>(`/tickets/${id}`),
    send: (body: string) => call<MyTicket>("/tickets", { body }),
    reply: (id: number, body: string) => call<MyTicket>(`/tickets/${id}/reply`, { body }),
  };
}

export type CustomerApi = ReturnType<typeof createCustomerApi>;
