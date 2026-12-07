export const MIN_LENGTH = 20; // Hirec rejects shorter reasons and free text

const isRatingId = (id) => id.endsWith('_choose');
const ratingKey = (id) => id.replace(/__?choose$/, '');
const trimUnderscore = (key) => key.replace(/_+$/, '');

/** Lists the editable fields of a form structure, keyed the same way as the backend. */
export function getFields(elements = []) {
  const fields = { ratings: [], inputs: [], texts: [] };
  for (const { tag = '', id = '', childInputs = [] } of elements) {
    const type = tag.toUpperCase();
    if (type === 'DIV' && isRatingId(id)) {
      fields.ratings.push({ key: ratingKey(id), options: childInputs });
      // Front PM renders Conclusion and Note as inputs; Hirec's length rule still applies to them
    } else if ((type === 'TEXTAREA' && !id.endsWith('_Reason')) || /^(Conclusion|Note)_?$/.test(id)) {
      fields.texts.push({ key: trimUnderscore(id) });
    } else if (type === 'INPUT') {
      fields.inputs.push({ key: id });
    }
  }
  return fields;
}

/** Shapes a generated payload so that it holds exactly the fields of the form. */
export function toFormPayload(raw, fields) {
  const byKey = Object.fromEntries(Object.entries(raw).map(([k, v]) => [trimUnderscore(k), v]));
  const payload = {};
  for (const { key } of fields.ratings) {
    const v = byKey[trimUnderscore(key)];
    payload[key] = { value: v?.value || '', reason: v?.reason || '' };
  }
  for (const { key } of [...fields.inputs, ...fields.texts]) {
    const v = byKey[trimUnderscore(key)];
    payload[key] = typeof v === 'string' ? v : '';
  }
  return payload;
}

const longEnough = (text) => text.trim().length >= MIN_LENGTH;

export const isRatingComplete = (entry) => Boolean(entry.value) && longEnough(entry.reason);
export const isTextComplete = (text) => longEnough(text);

export function countIncomplete(payload, fields) {
  return (
    fields.ratings.filter(({ key }) => !isRatingComplete(payload[key])).length +
    fields.texts.filter(({ key }) => !isTextComplete(payload[key])).length
  );
}
