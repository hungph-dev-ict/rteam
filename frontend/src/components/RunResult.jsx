import CopyButton from './CopyButton';
import { downloadJson } from '../json';

export default function RunResult({ result, run, onRetry, onRestart }) {
  return (
    <section className="card">
      <div className={`alert ${result.success ? 'alert-success' : 'alert-error'}`} role="status">
        <strong>{result.success ? 'Form filled and draft saved' : 'The run did not complete'}</strong>
        <div className="break">{result.message || result.error}</div>
      </div>

      {result.errors?.length > 0 && (
        <>
          <h3>Fields that failed ({result.errors.length})</h3>
          <ul className="log">
            {result.errors.map(({ field, error }, i) => <li key={i} className="text-error">{field}: {error}</li>)}
          </ul>
        </>
      )}

      {run && (
        <div>
          {!result.success && <p>Your data is kept. Rerun it as JSON, or take a copy.</p>}
          <div className="row">
            {!result.success && (
              <button type="button" className="btn btn-primary" onClick={onRetry}>Retry with this JSON</button>
            )}
            <CopyButton data={run.payload} label="Copy JSON" />
            <button type="button" className="btn btn-small" onClick={() => downloadJson(run.payload, `hirec_${run.form_type}.json`)}>
              Download JSON
            </button>
          </div>
        </div>
      )}

      {result.finalUrl && (
        <a className="break" href={result.finalUrl} target="_blank" rel="noreferrer">Open the form on Hirec</a>
      )}
      {result.logs && (
        <details>
          <summary>Technical log</summary>
          <pre className="log">{result.logs}</pre>
        </details>
      )}
      <button type="button" className="btn" onClick={onRestart}>Start over</button>
    </section>
  );
}
