import { TEAMS, type Ticket } from "./api";

const NO_TEAM = "Unassigned";

/** Tickets split by department, in the order of TEAMS. Empty ones are left out. */
export function byDepartment(tickets: Ticket[]) {
  return [...TEAMS, NO_TEAM]
    .map((name) => ({ name, list: tickets.filter((t) => (t.team ?? NO_TEAM) === name) }))
    .filter((group) => group.list.length > 0);
}

export type Queue = ReturnType<typeof byDepartment>[number];
