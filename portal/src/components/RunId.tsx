import { splitRunId } from '../lib/format';

/**
 * A run id with its last 8 characters emphasised (Doc 4 §6.3). `short` gives the list form
 * `run_01J9..6R0VWYCD`; otherwise the full id. Copy and hover always use the full id.
 * The styled halves are hidden from assistive tech, which reads the id as one word instead.
 */
export function RunId({ id, short = false }: { id: string; short?: boolean }) {
  const { head, tail } = splitRunId(id, short);
  return (
    <span className="run-id">
      <span className="sr-only">{head + tail}</span>
      <span aria-hidden="true">
        <span className="run-id-head">{head}</span>
        {tail ? <span className="run-id-tail">{tail}</span> : null}
      </span>
    </span>
  );
}
