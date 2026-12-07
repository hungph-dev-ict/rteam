// Hirec Form Filler only. The other features are parked in ./phase6/App.full.jsx.
import { useEffect, useRef, useState } from 'react';
import './hirec.css';
import * as api from './api';
import { countIncomplete, getFields, toFormPayload } from './payload';
import CopyButton from './components/CopyButton';
import History from './components/History';
import PayloadEditor from './components/PayloadEditor';
import RunProgress from './components/RunProgress';
import RunResult from './components/RunResult';
import useElapsed from './useElapsed';

const FORM_TYPES = ['BA', 'PM', 'SE'];
const STEPS = ['Input', 'Review', 'Result'];
const COOKIES = [
  { id: 'idsrv', storage: 'hirec_cookie_idsrv', label: 'idsrv', required: true },
  { id: 'idsrv_session', storage: 'hirec_cookie_idsrv_session', label: 'idsrv.session', required: true },
  { id: 'antiforgery', storage: 'hirec_cookie_antiforgery', label: '.AspNetCore.Antiforgery.TbVMJcqMN8o', required: false },
];

const loadCookies = () =>
  Object.fromEntries(COOKIES.map(({ id, storage }) => [id, localStorage.getItem(storage) || '']));

export default function App() {
  const [step, setStep] = useState(0);
  const [formType, setFormType] = useState('BA');
  const [mode, setMode] = useState('text'); // 'text' | 'json'
  const [url, setUrl] = useState('');
  const [comment, setComment] = useState('');
  const [json, setJson] = useState('');
  const [cookies, setCookies] = useState(loadCookies);
  const [structures, setStructures] = useState({});
  const [payload, setPayload] = useState(null);
  const [busy, setBusy] = useState(null); // null | 'generating' | 'running'
  const [events, setEvents] = useState([]);
  const [result, setResult] = useState(null);
  const [errors, setErrors] = useState([]);
  const [history, setHistory] = useState([]);
  const [historyError, setHistoryError] = useState('');
  const [lastRun, setLastRun] = useState(null); // what the latest run was given, to retry it
  const errorRef = useRef(null);
  const elapsed = useElapsed(busy);

  const refreshHistory = () =>
    api.getHistory()
      .then((items) => { setHistory(items); setHistoryError(''); })
      .catch((e) => setHistoryError(e.message));

  useEffect(() => {
    api.getFormStructures()
      .then(setStructures)
      .catch((e) => setErrors([`Could not load the form definitions: ${e.message}`]));
    refreshHistory();
  }, []);

  // A run started earlier (or in another tab) finishes on the server: keep its status current
  const hasRunning = history.some((item) => item.status === 'running');
  useEffect(() => {
    if (!hasRunning) return undefined;
    const timer = setInterval(refreshHistory, 3000);
    return () => clearInterval(timer);
  }, [hasRunning]);

  useEffect(() => {
    if (errors.length) errorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [errors]);

  const fields = getFields(structures[formType]?.elements);
  const hasCookies = COOKIES.every(({ id, required }) => !required || cookies[id].trim());
  const ready = url.trim() && hasCookies && (mode === 'text' ? comment.trim() && fields.ratings.length : json.trim());
  const incomplete = step === 1 ? countIncomplete(payload, fields) : 0;

  const setCookie = ({ id, storage }, value) => {
    setCookies((prev) => ({ ...prev, [id]: value }));
    localStorage.setItem(storage, value);
  };

  const run = async (data, note) => {
    setBusy('running');
    setEvents([]);
    setResult(null);
    setErrors([]);
    const base = { url: url.trim(), form_type: formType, payload: data, comment: note };
    setLastRun(base);
    try {
      // Saved first so the payload survives a crashed run
      const saved = await api.saveJson(base).catch(() => null);
      setResult(await api.fillFormStream(
        {
          ...base,
          history_id: saved?.history_id,
          cookie_antiforgery: cookies.antiforgery.trim(),
          cookie_idsrv: cookies.idsrv.trim(),
          cookie_idsrv_session: cookies.idsrv_session.trim(),
        },
        (event) => {
          setEvents((prev) => [...prev, event]);
          if (event.phase === 'launching') refreshHistory();
        },
      ));
    } catch (e) {
      setResult({ success: false, error: e.message });
    }
    setStep(2);
    setBusy(null);
    refreshHistory();
  };

  const generate = async () => {
    setBusy('generating');
    try {
      const data = await api.generatePayload({ comment: comment.trim(), form_type: formType });
      if (!data.success) throw new Error(data.error || 'Generation failed');
      setPayload(toFormPayload(data.payload, fields));
      setStep(1);
    } catch (e) {
      setErrors([e.message]);
    }
    setBusy(null);
  };

  const runJson = async () => {
    let data;
    try {
      data = JSON.parse(json);
    } catch (e) {
      setErrors([`Invalid JSON: ${e.message}`]);
      return;
    }
    if (typeof data !== 'object' || data === null || Array.isArray(data)) {
      setErrors(['The JSON must be an object of fields: { "Field name": … }']);
      return;
    }
    setBusy('running');
    try {
      const check = await api.validateJson({ form_type: formType, payload: data });
      if (!check.valid) {
        setErrors(check.errors);
        setBusy(null);
        return;
      }
    } catch (e) {
      setErrors([`Could not validate the JSON: ${e.message}`]);
      setBusy(null);
      return;
    }
    await run(data, '');
  };

  const submit = (event) => {
    event.preventDefault();
    setErrors([]);
    if (mode === 'text') generate();
    else runJson();
  };

  const restart = () => {
    setStep(0);
    setPayload(null);
    setResult(null);
    setErrors([]);
  };

  const reuse = (item) => {
    restart();
    setMode('json');
    setJson(JSON.stringify(item.payload || {}, null, 2));
    if (item.url) setUrl(item.url);
    if (item.form_type) setFormType(item.form_type);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="page">
      <header className="row between">
        <div>
          <h1>Hirec Form Filler</h1>
          <p className="muted">Turn interview notes into a completed Hirec feedback form.</p>
        </div>
        <ol className="steps">
          {STEPS.map((name, i) => (
            <li key={name} className={i === (busy === 'running' ? 2 : step) ? 'active' : ''}>{i + 1}. {name}</li>
          ))}
        </ol>
      </header>

      <div className="layout">
      <main>
      {errors.length > 0 && (
        <div className="alert alert-error" role="alert" ref={errorRef}>
          {errors.map((e) => <div key={e}>{e}</div>)}
        </div>
      )}

      {step === 0 && busy !== 'running' && (
        <form className="card" onSubmit={submit}>
          <fieldset disabled={Boolean(busy)}>
            <div className="row between">
              <div className="segmented" role="group" aria-label="Form type">
                {FORM_TYPES.map((type) => (
                  <button key={type} type="button" aria-pressed={formType === type} onClick={() => setFormType(type)}>
                    {type}
                  </button>
                ))}
              </div>
              <div className="segmented" role="group" aria-label="Input mode">
                <button type="button" aria-pressed={mode === 'text'} onClick={() => setMode('text')}>Notes</button>
                <button type="button" aria-pressed={mode === 'json'} onClick={() => setMode('json')}>JSON</button>
              </div>
            </div>

            <label className="field">
              <span>Hirec form URL</span>
              <input
                type="url"
                placeholder="https://app.hirec.vn/feedback/interview-scheduled/..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
            </label>

            {mode === 'text' ? (
              <label className="field">
                <span>Interview notes</span>
                <textarea
                  rows={7}
                  placeholder={`Overall assessment of the ${formType} candidate…`}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
              </label>
            ) : (
              <label className="field">
                <span>JSON payload</span>
                <textarea
                  rows={10}
                  className="mono"
                  placeholder={'{\n  "Japanese_Listening": { "value": "N2", "reason": "Follows business conversation comfortably." },\n  "Conclusion": "A strong fit for this position."\n}'}
                  value={json}
                  onChange={(e) => setJson(e.target.value)}
                />
              </label>
            )}

            <details className="cookies" open={!hasCookies || undefined}>
              <summary>
                Hirec cookies
                <span className={`badge ${hasCookies ? 'badge-success' : 'badge-error'}`}>
                  {hasCookies ? 'Set' : 'Required'}
                </span>
              </summary>
              <p className="muted">
                Saved in this browser and sent to the app server only to run the automation. Treat them like a password.
              </p>
              <ol className="muted howto">
                <li>Sign in to app.hirec.vn in Chrome.</li>
                <li>Open DevTools (F12, or ⌥⌘I on Mac) → Application → Cookies → https://auth.hirec.vn.</li>
                <li>No auth.hirec.vn in the list? Open https://auth.hirec.vn in a tab, then check again.</li>
                <li>Copy the Value of each cookie below into its field.</li>
              </ol>
              {COOKIES.map((cookie) => (
                <label key={cookie.id} className="field">
                  <span>{cookie.label}{!cookie.required && <em> (optional)</em>}</span>
                  <input
                    type="password"
                    autoComplete="off"
                    className="mono"
                    value={cookies[cookie.id]}
                    onChange={(e) => setCookie(cookie, e.target.value)}
                  />
                </label>
              ))}
            </details>

            <button type="submit" className="btn btn-primary btn-block" disabled={!ready}>
              {mode === 'text'
                ? busy === 'generating' ? `Generating with AI… ${elapsed}s` : 'Generate form data'
                : 'Validate and fill form'}
            </button>
          </fieldset>
        </form>
      )}

      {step === 1 && busy !== 'running' && (
        <section className="card">
          <div className="row between">
            <h2>Review Form {formType}</h2>
            <CopyButton data={payload} label="Copy JSON" />
          </div>
          {incomplete > 0 && (
            <div className="alert alert-warn">
              {incomplete} field(s) still need a value and at least 20 characters. They are highlighted below.
            </div>
          )}
          <PayloadEditor fields={fields} payload={payload} onChange={setPayload} disabled={Boolean(busy)} />
          <div className="actions">
            <button type="button" className="btn" disabled={Boolean(busy)} onClick={restart}>Back</button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={Boolean(busy) || incomplete > 0}
              onClick={() => run(payload, comment.trim())}
            >
              Fill form on Hirec
            </button>
          </div>
        </section>
      )}

      {busy === 'running' && <RunProgress events={events} elapsed={elapsed} formType={formType} />}

      {step === 2 && result && !busy && (
        <RunResult
          result={result}
          run={lastRun}
          onRetry={() => reuse({ payload: lastRun.payload, url: lastRun.url, form_type: lastRun.form_type })}
          onRestart={restart}
        />
      )}
      </main>

      <aside>
        <History
          items={history}
          error={historyError}
          onReuse={reuse}
          onRefresh={refreshHistory}
          disabled={Boolean(busy)}
        />
      </aside>
      </div>
    </div>
  );
}
