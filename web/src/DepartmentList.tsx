import type { ReactNode } from "react";
import type { Ticket } from "./api";
import type { Queue } from "./queues";

type Props = {
  queues: Queue[]; // all of them, for the filter
  department: string; // "": show every department
  onDepartment: (name: string) => void;
  selected: number | undefined;
  onSelect: (id: number) => void;
  detail: (ticket: Ticket) => ReactNode;
};

/** One page, one queue per department. */
export default function DepartmentList(props: Props) {
  const { queues, department, selected } = props;
  const total = queues.reduce((sum, queue) => sum + queue.list.length, 0);

  return (
    <>
      <label>
        Department
        <select value={department} onChange={(e) => props.onDepartment(e.target.value)}>
          <option value="">All departments ({total})</option>
          {queues.map((queue) => (
            <option key={queue.name} value={queue.name}>
              {queue.name} ({queue.list.length})
            </option>
          ))}
        </select>
      </label>
      {queues
        .filter((queue) => !department || queue.name === department)
        .map((queue) => (
          <details key={queue.name} className="queue" open>
            <summary>
              {queue.name} <span>{queue.list.length}</span>
            </summary>
            <ul>
              {queue.list.map((t) => (
                <li key={t.id}>
                  <button
                    className={t.id === selected ? "row on" : "row"}
                    onClick={() => props.onSelect(t.id)}
                  >
                    <strong>
                      #{t.id} {t.subject || t.body.slice(0, 50)}
                    </strong>
                    <small>{props.detail(t)}</small>
                  </button>
                </li>
              ))}
            </ul>
          </details>
        ))}
    </>
  );
}
