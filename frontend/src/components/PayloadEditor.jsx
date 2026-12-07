import { MIN_LENGTH, isRatingComplete, isTextComplete } from '../payload';

function Counter({ text }) {
  const length = text.trim().length;
  if (length >= MIN_LENGTH) return null;
  return <span className="hint hint-warn">{length}/{MIN_LENGTH} characters</span>;
}

export default function PayloadEditor({ fields, payload, onChange, disabled }) {
  const set = (key, value) => onChange({ ...payload, [key]: value });

  return (
    <fieldset className="editor" disabled={disabled}>
      <h3>Ratings</h3>
      {fields.ratings.map(({ key, options }) => {
        const entry = payload[key];
        return (
          <div key={key} className={`rating ${isRatingComplete(entry) ? '' : 'incomplete'}`}>
            <div className="rating-name">{key}</div>
            <select
              aria-label={`${key} value`}
              value={entry.value}
              onChange={(e) => set(key, { ...entry, value: e.target.value })}
            >
              <option value="">Select…</option>
              {/* keep a generated value visible even if the form does not list it */}
              {entry.value && !options.includes(entry.value) && <option value={entry.value}>{entry.value}</option>}
              {options.map((option) => <option key={option} value={option}>{option}</option>)}
            </select>
            <div>
              <textarea
                aria-label={`${key} reason`}
                rows={2}
                placeholder="Reason"
                value={entry.reason}
                onChange={(e) => set(key, { ...entry, reason: e.target.value })}
              />
              <Counter text={entry.reason} />
            </div>
          </div>
        );
      })}

      {fields.inputs.length > 0 && <h3>Additional details (optional)</h3>}
      {fields.inputs.map(({ key }) => (
        <label key={key} className="field field-inline">
          <span>{key}</span>
          <input type="text" value={payload[key]} onChange={(e) => set(key, e.target.value)} />
        </label>
      ))}

      <h3>Summary</h3>
      {fields.texts.map(({ key }) => (
        <label key={key} className={`field ${isTextComplete(payload[key]) ? '' : 'incomplete'}`}>
          <span>{key}</span>
          <textarea rows={3} value={payload[key]} onChange={(e) => set(key, e.target.value)} />
          <Counter text={payload[key]} />
        </label>
      ))}
    </fieldset>
  );
}
