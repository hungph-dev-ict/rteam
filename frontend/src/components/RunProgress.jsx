import { useEffect, useRef } from 'react';

const STAGES = [
  { phase: 'launching', label: 'Start the browser' },
  { phase: 'navigating', label: 'Open the Hirec page and sign in' },
  { phase: 'selecting_form', label: 'Select the feedback form' },
  { phase: 'filling', label: 'Fill the fields' },
  { phase: 'saving', label: 'Save the draft' },
];

export default function RunProgress({ events, elapsed, formType }) {
  const logRef = useRef(null);
  const fieldEvents = events.filter((e) => e.type === 'field');

  useEffect(() => {
    logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [fieldEvents.length]);

  const phases = events.filter((e) => e.type === 'phase').map((e) => e.phase);
  const current = phases.includes('saved')
    ? STAGES.length
    : Math.max(0, ...phases.map((p) => STAGES.findIndex((s) => s.phase === p)));

  const last = fieldEvents.at(-1);
  const total = last?.total ?? events.find((e) => e.phase === 'filling')?.total ?? 0;
  const filled = last?.filled ?? 0;
  const failed = last?.failed ?? 0;

  return (
    <section className="card" aria-live="polite">
      <div className="row between">
        <h2>Filling Form {formType}…</h2>
        <span className="muted">{elapsed}s (stops at 360s)</span>
      </div>

      <ol className="stages">
        {STAGES.map((stage, i) => (
          <li key={stage.phase} className={i < current ? 'done' : i === current ? 'current' : ''}>
            {stage.label}
            {stage.phase === 'filling' && total > 0 && (
              <span className="muted"> — {filled} of {total} filled{failed > 0 && <span className="text-error">, {failed} failed</span>}</span>
            )}
          </li>
        ))}
      </ol>

      <progress value={filled + failed} max={total || 1} />

      <div className="log" ref={logRef}>
        {fieldEvents.length === 0 && <div className="muted">Fields appear here as they are filled.</div>}
        {fieldEvents.map((e, i) => (
          <div key={i} className={e.status === 'error' ? 'text-error' : ''}>
            {e.status === 'error' ? '✕' : '✓'} {e.field}{e.kind !== 'text' && ` (${e.kind})`}
            {e.value !== undefined && ` → ${e.value}`}
            {e.error && `: ${e.error}`}
          </div>
        ))}
      </div>
    </section>
  );
}
