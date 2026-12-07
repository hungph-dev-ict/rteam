/**
 * hirec_runner.js — Headless Hirec feedback form filler.
 * Reads JSON config from stdin or --config=<file>.
 *
 * Input JSON:
 * {
 *   "url": "https://app.hirec.vn/feedback/...",
 *   "form_type": "BA" | "PM" | "SE",   // optional, used to select Feedback Form dropdown
 *   "payload": { ... structured form data from LLM ... },
 *   "cookies": { "antiforgery": "...", "idsrv": "...", "idsrv_session": "..." }
 * }
 */

const { chromium } = require('playwright');
const fs = require('fs');

/**
 * Emit a structured progress event on stderr for real-time streaming.
 * Backend parses lines starting with [PROGRESS] as JSON events.
 */
function progress(data) {
  process.stderr.write(`[PROGRESS]${JSON.stringify(data)}\n`);
}

// Safe CSS escaping for attribute selectors
function esc(id) {
  return id.replace(/["\\\n\r]/g, '\\$&');
}

const FIELD_TIMEOUT = 3000;
// The Hirec app is heavy: on a 0.1 CPU server it can take well over 20s to appear
const PAGE_TIMEOUT = Number(process.env.HIREC_PAGE_TIMEOUT_MS) || 90000;
const normalize = (text) => String(text).replace(/\s+/g, '').toLowerCase();
const firstLine = (err) => err.message.replace(/\u001b\[[0-9;]*m/g, '').split('\n')[0];
const siteOf = (url) => new URL(url).hostname.split('.').slice(-2).join('.');

/** Waits briefly for a field, and says so in plain words when the form does not have it. */
async function need(locator, what) {
  try {
    await locator.first().waitFor({ state: 'attached', timeout: FIELD_TIMEOUT });
  } catch {
    throw new Error(`${what} was not found on the form`);
  }
  return locator.first();
}

const isEmpty = (v) => v === undefined || v === null || v === '';

/**
 * Checks a radio. A mouse-like check() can time out on a slow server (it waits for the
 * page to settle), so fall back to clicking the element itself, then confirm it took.
 */
async function select(radio) {
  try {
    await radio.check();
  } catch {
    await radio.evaluate((el) => el.click());
    if (!await radio.isChecked()) throw new Error('The option was clicked but Hirec did not select it');
  }
}

/**
 * Turns the payload into one task per thing to fill, so a failing rating does not
 * also drop its reason. Empty values are skipped: the draft keeps what it holds.
 */
function buildTasks(page, payload) {
  const tasks = [];
  for (const [key, value] of Object.entries(payload)) {
    const base = esc(key.replace(/_+$/, ''));

    if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
      if (!isEmpty(value.value)) {
        tasks.push({
          field: key, kind: 'rating', value: value.value,
          run: async () => {
            const group = await need(page.locator(`[id="${base}_choose"], [id="${base}__choose"]`), 'This rating');
            const options = await group.locator('input').evaluateAll((els) => els.map((el) => el.value));
            const index = options.findIndex((o) => normalize(o) === normalize(value.value));
            if (index < 0) throw new Error(`"${value.value}" is not an option of this rating`);
            await select(group.locator('input').nth(index));
          },
        });
      }
      if (!isEmpty(value.reason)) {
        tasks.push({
          field: key, kind: 'reason',
          run: async () => {
            const box = await need(page.locator(`textarea[id="${base}_Reason"], textarea[id="${base}__Reason"]`), 'The reason box');
            await box.fill(String(value.reason));
          },
        });
      }
    } else if (!isEmpty(value)) {
      tasks.push({
        field: key, kind: 'text',
        run: async () => {
          if (typeof value === 'object') throw new Error('Unsupported value: expected text or {value, reason}');
          const ids = [key, `${key}_`, `${key}__`].map(esc);
          const box = await need(page.locator(ids.map((id) => `textarea[id="${id}"], input[id="${id}"]`).join(', ')), 'This text box');
          await box.fill(String(value));
        },
      });
    }
  }
  return tasks;
}

// Mapping form_type → Feedback Form option title on Hirec
const FEEDBACK_FORM_MAP = {
  'BA': 'FJP_InterviewChecklist_v1.1_BA',
  'PM': 'FJP_InterviewChecklist_v1.1_Front_PM',
  'SE': 'FJP_InterviewChecklist_v1.1_Front_SE',
};

/** Picks the feedback form. Filling the wrong form would corrupt the draft, so failure stops the run. */
/** Says where the browser got stuck, so the user is not sent after the wrong cause. */
async function whyNoForm(page) {
  const { hostname, pathname } = new URL(page.url());
  const body = await page.locator('body').innerText({ timeout: 5000 }).catch(() => '');
  const text = body.replace(/\s+/g, ' ').trim();
  process.stderr.write(`[hirec_runner] Stuck at ${hostname}${pathname}. Page text: ${text.slice(0, 300) || '(empty)'}\n`);

  if (hostname === 'auth.hirec.vn') {
    return 'Hirec asked you to sign in: the cookies are missing, wrong or expired. Copy idsrv and idsrv.session again.';
  }
  const waited = Math.round(PAGE_TIMEOUT / 1000);
  if (text.length < 40) {
    return `The Hirec page was still blank or loading after ${waited}s (at ${hostname}). The server may be too slow: try again.`;
  }
  return `The page loaded but has no feedback form after ${waited}s (at ${hostname}${pathname}). Check the URL and your access; the technical log shows what the page said.`;
}

async function selectForm(page, label) {
  const selected = page.locator('.ant-select-selection-item').first();
  const current = async () => (await selected.count()) ? selected.getAttribute('title') : null;
  if (await current() === label) return;

  try {
    await page.locator('.ant-select-selector').first().click();
    // The dropdown uses virtual scroll: type to filter so the option gets rendered
    await page.keyboard.type('FJP', { delay: 80 });
    await page.locator(`.ant-select-item-option[title="${label}"]`).click({ timeout: 8000 });
    await page.waitForTimeout(1500);
  } catch (err) {
    throw new Error(`Could not select "${label}" in the Feedback Form list: ${firstLine(err)}`);
  }
  if (await current() !== label) throw new Error(`The Feedback Form list did not switch to "${label}".`);
}

/** Clicks "Save draft" and returns why it failed, or null when Hirec accepted it. */
async function saveDraft(page, pageUrl) {
  try {
    const button = page.locator('button:has-text("Save draft"), button:has-text("Lưu nháp")').first();
    if (await button.count() === 0) return 'the "Save draft" button was not found';

    const request = page.waitForResponse(
      (r) => ['POST', 'PUT', 'PATCH'].includes(r.request().method()) && siteOf(r.url()) === siteOf(pageUrl),
      { timeout: 15000 },
    ).catch(() => null);
    await button.click();
    const response = await request;
    if (!response) return 'Hirec sent no save request after the click';
    if (!response.ok()) return `Hirec rejected the save (HTTP ${response.status()})`;

    await page.waitForTimeout(1500);
    const alert = page.locator('.ant-message-error, .ant-notification-notice-error, .ant-form-item-explain-error').first();
    if (await alert.isVisible()) return `Hirec showed an error: ${(await alert.innerText()).trim()}`;
    return null;
  } catch (err) {
    return firstLine(err);
  }
}

async function run(config) {
  const { url, payload = {}, cookies: cookieValues = {}, form_type } = config;

  if (!url) throw new Error('Missing required field: url');
  const formLabel = FEEDBACK_FORM_MAP[String(form_type).toUpperCase()];
  if (!formLabel) throw new Error(`Unknown form type: ${form_type}`);

  const cookies = [
    {
      name: '.AspNetCore.Antiforgery.TbVMJcqMN8o',
      value: cookieValues.antiforgery || '',
      domain: 'auth.hirec.vn', path: '/', httpOnly: true, secure: true,
    },
    {
      name: 'idsrv',
      value: cookieValues.idsrv || '',
      domain: 'auth.hirec.vn', path: '/', httpOnly: true, secure: true,
    },
    {
      name: 'idsrv.session',
      value: cookieValues.idsrv_session || '',
      domain: 'auth.hirec.vn', path: '/', httpOnly: false, secure: true,
    },
  ];

  const phase = (name, message, extra = {}) => {
    progress({ type: 'phase', phase: name, message, ...extra });
    process.stderr.write(`[hirec_runner] ${message}\n`);
  };

  phase('launching', 'Starting the browser...');
  let browser;
  try {
    browser = await chromium.launch({
      headless: true,
      args: [
        '--no-sandbox',
        '--disable-setuid-sandbox',
        '--disable-dev-shm-usage',
        '--disable-gpu',
        '--single-process',
        '--no-zygote',
      ],
    });
  } catch (err) {
    throw new Error(`Could not start the browser: ${firstLine(err)}`);
  }

  try {
    const context = await browser.newContext({ ignoreHTTPSErrors: true });
    const usableCookies = cookies.filter((c) => c.value);
    if (usableCookies.length) await context.addCookies(usableCookies);

    const page = await context.newPage();

    // Block non-essential heavy resources to speed up page loading
    await page.route('**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,otf,mp4,webm}', (route) => route.abort());

    phase('navigating', 'Opening the Hirec page...');
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: PAGE_TIMEOUT });
    } catch (err) {
      throw new Error(`Could not open the page: ${firstLine(err)}`);
    }

    // A signed-in session may bounce through auth.hirec.vn before the form renders,
    // so wait for the form itself and only then decide why it is missing.
    try {
      await page.locator('.ant-select-selector').first().waitFor({ state: 'visible', timeout: PAGE_TIMEOUT });
    } catch {
      throw new Error(await whyNoForm(page));
    }
    await page.waitForTimeout(500);
    const currentUrl = page.url();

    phase('selecting_form', `Selecting ${formLabel}...`);
    await selectForm(page, formLabel);

    page.setDefaultTimeout(FIELD_TIMEOUT);
    const tasks = buildTasks(page, payload);
    const total = tasks.length;
    let filled = 0;
    const errors = [];
    phase('filling', `Filling ${total} fields...`, { total });

    for (const { field, kind, value, run: fillOne } of tasks) {
      const label = kind === 'text' ? field : `${field} (${kind})`;
      try {
        await fillOne();
        filled++;
        progress({ type: 'field', field, kind, value, status: 'ok', filled, failed: errors.length, total });
        process.stderr.write(`  ok    ${label}\n`);
      } catch (err) {
        const error = firstLine(err);
        errors.push({ field: label, error });
        progress({ type: 'field', field, kind, status: 'error', error, filled, failed: errors.length, total });
        process.stderr.write(`  FAIL  ${label}: ${error}\n`);
      }
    }

    // Save even after field errors, so the fields that did go in are kept
    let saveError = null;
    if (filled > 0) {
      phase('saving', 'Saving the draft...');
      saveError = await saveDraft(page, currentUrl);
      if (saveError) process.stderr.write(`[hirec_runner] Save draft failed: ${saveError}\n`);
      else phase('saved', 'Draft saved.');
    }

    const problems = [];
    if (filled === 0) problems.push('nothing was filled, so no draft was saved');
    if (errors.length > 0) problems.push(`${errors.length} field(s) failed`);
    if (saveError) problems.push(`the draft was not saved: ${saveError}`);

    return {
      success: problems.length === 0,
      message: problems.length === 0
        ? `Filled ${filled} fields and saved the draft.`
        : `Filled ${filled} of ${total} fields; ${problems.join('; ')}.`,
      filled,
      total,
      errors,
      draftSaved: filled > 0 && !saveError,
      finalUrl: currentUrl,
    };
  } finally {
    await browser.close();
  }
}

async function main() {
  let config;
  const configArgIdx = process.argv.findIndex(a => a.startsWith('--config='));
  if (configArgIdx !== -1) {
    const filePath = process.argv[configArgIdx].replace('--config=', '');
    config = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
  } else {
    const chunks = [];
    for await (const chunk of process.stdin) chunks.push(chunk);
    config = JSON.parse(Buffer.concat(chunks).toString('utf-8'));
  }

  const result = await run(config);
  process.stdout.write(JSON.stringify(result) + '\n');
}

main().catch(err => {
  process.stdout.write(JSON.stringify({ success: false, error: firstLine(err) }) + '\n');
  process.exit(1);
});
