export type Status = "waiting_review" | "needs_reply" | "waiting_customer" | "replied";

export type Ticket = {
  id: number;
  subject: string;
  body: string;
  status: Status;
  outcome: string;
  reason: string;
  team: string | null;
  priority: string | null;
  path: string[];
  draft_reply: string | null;
  article_ids: string[];
  final_reply: string | null;
};

export const TEAMS = [
  "Technical Support",
  "Product Support",
  "Customer Service",
  "IT Support",
  "Billing and Payments",
  "Returns and Exchanges",
  "Service Outages and Maintenance",
  "Sales and Pre-Sales",
  "Human Resources",
  "General Inquiry",
];

export const STATUS_TEXT: Record<Status, string> = {
  waiting_review: "Check the draft",
  needs_reply: "Write a reply",
  waiting_customer: "Waiting for customer",
  replied: "Replied",
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Every call carries the key. It is typed by the person, never built into the app. */
export function createApi(key: string) {
  async function call<T>(path: string, body?: object): Promise<T> {
    const response = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: { "X-API-Key": key, "Content-Type": "application/json" },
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
    queue: () => call<Ticket[]>("/reviews"),
    approve: (id: number, reply: string, team: string) =>
      call<Ticket>(`/reviews/${id}/approve`, { reply, team: team || null }),
    reject: (id: number, note: string) => call<Ticket>(`/reviews/${id}/reject`, { note }),
    submit: (subject: string, body: string) => call<Ticket>("/tickets", { subject, body }),
    customerReply: (id: number, body: string) =>
      call<Ticket>(`/tickets/${id}/reply`, { body }),
  };
}

export type Api = ReturnType<typeof createApi>;
