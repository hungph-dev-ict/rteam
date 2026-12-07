import { useEffect, useRef } from 'react';
import CopyButton from './CopyButton';
import { downloadJson } from '../json';

const STATUS_LABELS = { saved: 'Not run', running: 'Running', success: 'Success', failed: 'Failed', error: 'Failed' };

export default function History({ items, error, onReuse, onRefresh, disabled }) {
  const listRef = useRef(null);
  const newest = items[0]?.id;

  useEffect(() => {
    listRef.current.scrollTop = 0; // a new run must be visible without scrolling
  }, [newest]);

  return (
    <section className="card history-card">
      <div className="row between">
        <h2>Run history <span className="muted">({items.length})</span></h2>
        <button type="button" className="btn btn-small" onClick={onRefresh}>Refresh</button>
      </div>

      {error && <div className="alert alert-error">Could not load the history: {error}</div>}
      {!error && items.length === 0 && <p className="muted">No runs yet.</p>}

      <ul className="history" ref={listRef}>
        {items.map((item) => {
          const status = STATUS_LABELS[item.status] ? item.status : 'failed';
          return (
            <li key={item.id}>
              <div className="row">
                <span className={`badge badge-${status}`}>{STATUS_LABELS[status]}</span>
                <strong>Form {item.form_type || 'BA'}</strong>
                <span className="muted">{new Date(item.timestamp).toLocaleString('en-GB', { dateStyle: 'short', timeStyle: 'short' })}</span>
              </div>
              <div className="muted truncate" title={item.url}>…{item.url?.slice(-34)}</div>
              {(status === 'failed' || status === 'error') && item.message && (
                <div className="text-error clamp" title={item.message}>{item.message}</div>
              )}
              <div className="row">
                <button type="button" className="btn btn-small" disabled={disabled} onClick={() => onReuse(item)}>
                  Reuse
                </button>
                <CopyButton data={item.payload} />
                <button
                  type="button"
                  className="btn btn-small"
                  onClick={() => downloadJson(item.payload, `hirec_${item.form_type}_${item.id}.json`)}
                >
                  Download
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
