import { useState } from 'react';
import { copyJson } from '../json';

export default function CopyButton({ data, label = 'Copy' }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    await copyJson(data);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <button type="button" className="btn btn-small" onClick={copy}>
      {copied ? 'Copied' : label}
    </button>
  );
}
