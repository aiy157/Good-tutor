// Real local inference. TEST_PART=demo or TEST_PART=notes runs just one flow.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'

const target = process.env.TEST_URL || 'http://127.0.0.1:8080'
assert.match(target, /^http:\/\/127\.0\.0\.1:[1-9]\d{0,4}\/?$/)
const { origin } = new URL(target)
const part = process.env.TEST_PART || 'all'
assert(['demo', 'notes', 'all'].includes(part), 'Choose demo, notes or all.')
const mode = 'local_ollama'
const model = 'qwen3:8b'
const timeout = 690000
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH
    ? { executablePath: process.env.CHROME_PATH }
    : { channel: process.env.CHROME_CHANNEL || 'chrome' }),
})

try {
  const page = await browser.newPage({ reducedMotion: 'reduce', serviceWorkers: 'block' })
  page.setDefaultTimeout(15000)
  const health = await page.request.get(origin + '/api/health', { maxRedirects: 0 })
  assert.equal(health.status(), 200)
  const config = await health.json()
  assert(
    config.status === 'ok' && config.mode === mode && config.model === model,
    'Local Qwen3 required.',
  )

  // Allow only same-origin reads and one expected synthetic POST per explicit action.
  let allowed
  const errors = []
  page.on('pageerror', () => errors.push('Uncaught page error'))
  await page.route('**/*', async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    let safe = url.origin === origin && req.method() === 'GET'
    if (req.method() === 'POST' && allowed) {
      safe =
        req.url() === origin + allowed.path &&
        req.headers()['x-lesson-mode'] === mode &&
        isDeepStrictEqual(req.postDataJSON(), allowed.body)
      if (safe) allowed = undefined
    }
    if (!safe) {
      errors.push('Blocked unexpected destination, mode or payload')
      return route.abort()
    }
    // Playwright normally follows redirects without re-running route handlers.
    const response = await route.fetch({ maxRedirects: 0, timeout }).catch(() => null)
    if (!response) {
      errors.push('Local service unreachable or timed out')
      return route.abort()
    }
    if (response.status() >= 300 && response.status() < 400) {
      errors.push('Blocked redirect')
      return route.abort()
    }
    await route.fulfill({ response })
  })

  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const click = (name) => button(name).click()
  async function home() {
    await page.goto(origin)
    await page.getByText('Local Qwen3 8B · How this demo works', { exact: true }).waitFor()
  }
  async function post(action, path, body) {
    assert.deepEqual(errors, [])
    allowed = { path, body }
    const start = Date.now()
    const [request] = await Promise.all([
      page.waitForRequest((r) => r.method() === 'POST'),
      click(action),
    ])
    const response = await request.response()
    assert.deepEqual(errors, [])
    assert(response, path + ' failed before receiving a response')
    console.log(path, response.status(), Math.round((Date.now() - start) / 1000) + 's')
    assert.equal(response.status(), 200)
    assert.equal(allowed, undefined)
    assert.deepEqual(errors, [])
    return response.json()
  }

  async function teach(action, text, rule) {
    const teaching = { topic: 'average', text }
    const preview = await post(action, '/api/interpret', teaching)
    assert.equal(preview.rule, rule)
    assert(typeof preview.proof === 'string' && preview.proof.length > 0)
    assert.deepEqual(
      preview.beliefs.map((b) => b.id),
      ['B1', 'B2'],
    )
    for (const b of preview.beliefs) assert(b.quote && text.includes(b.quote))
    const changed = rule === 'weighted'
    if (!changed) await click('Yes, test my rule')
    const exam = await post(changed ? 'Replay both cases' : 'Exactly 70', '/api/exam', {
      ...teaching,
      rule,
      proof: preview.proof,
    })
    assert.deepEqual(exam.beliefs, preview.beliefs)
    assert.deepEqual(
      exam.cases.map((c) => c.expected),
      ['70', '65'],
    )
    assert.deepEqual(
      exam.cases.map((c) => c.answer),
      ['70', changed ? '65' : '70'],
    )
    assert.equal(exam.diagnosis, changed ? 'verified' : 'misconception')
    assert.equal(exam.blamedId, changed ? null : 'B2')
    for (const c of exam.cases) {
      assert.deepEqual([...new Set(c.steps.flatMap((s) => s.ids))], ['B1', 'B2'])
    }
    return exam
  }

  if (part !== 'notes') {
    await home()
    const exam = await teach(
      'Try the Qwen3 demo',
      'Add both class averages, then divide by two.',
      'equal',
    )
    await page.getByText('Why did Filo get 70?', { exact: true }).waitFor()
    assert.deepEqual(await page.locator('.attempt .compare b').allTextContents(), ['70', '65'])
    await click('[B1]')
    assert.equal(await page.locator('.quote mark').textContent(), exam.beliefs[0].quote)
    await click('[B2]')
    assert.equal(await page.locator('mark.blame').textContent(), exam.beliefs[1].quote)
    await click('What Filo saw')
    const shown = await page.locator('dialog').innerText()
    for (const b of exam.beliefs) assert(shown.includes(b.statement))
    assert(!shown.includes('65') && !shown.includes('Exactly 70'))
    await click('Close')
    await click('Edit my rule')
    await click('Use the demo correction')
    await teach(
      'Teach Filo',
      'Multiply each average by its class size. Add the products and divide by the total number of students.',
      'weighted',
    )
    await page.getByText('What changed for Filo?', { exact: true }).waitFor()
    assert.deepEqual(await page.locator('.replay .compare b').allTextContents(), ['70', '65'])
    console.log('Qwen3 demo passed. Both cases, confirmed citations, tracing and repair verified.')
  }

  if (part !== 'demo') {
    const passage = 'A triangle has three sides.'
    const text = 'A triangle has four sides.'
    await home()
    await click('Upload notes')
    await page.getByLabel('Paste text').fill(passage)
    await click('Use these notes')
    await click('Start teaching')
    await page.getByLabel('Your explanation').fill(text)
    const review = await post('Compare with Qwen3', '/api/notes/review', { text, passage })
    assert.equal(review.verdict, 'CONTRADICTED')
    assert(review.learner_quote && text.includes(review.learner_quote))
    assert(review.source_quote && passage.includes(review.source_quote))
    await page.getByText(/conflicts with/).waitFor()
    console.log('Qwen3 Custom Notes passed. Exact evidence and opt-in request verified.')
  }
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
