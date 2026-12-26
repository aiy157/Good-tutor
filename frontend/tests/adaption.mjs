// Run against a supervised loopback server or opt in to the public Live deployment.
// Requests use synthetic teaching only. Up to 8 calls per lesson and 1 for notes.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'

import { writeFile } from 'node:fs/promises'

const args = process.argv.slice(2)
const isPublic = args.includes('--public')
assert(args.includes('--live'), 'Pass --live to use Adaption credits for synthetic data.')
assert(args.length === (isPublic ? 2 : 1), 'Usage: node frontend/tests/adaption.mjs --live [--public]')
assert(!isPublic || process.env.TEST_URL === undefined, 'Unset TEST_URL before using --public.')
const target = isPublic ? 'https://blankslate-filo.vercel.app' : process.env.TEST_URL || ''
if (!isPublic) assert.match(target, /^http:\/\/127\.0\.0\.1:[1-9]\d{0,4}\/?$/)
const { origin } = new URL(target)
const part = process.env.TEST_PART || (isPublic ? 'demo' : 'all')
assert(
  ['demo', 'notes', 'merge', 'challenge', 'rounding', 'all'].includes(part),
  'Choose demo, notes, merge, challenge, rounding or all.',
)
const challenge = part === 'challenge' || part === 'rounding'
const classSize = part === 'rounding' ? 54 : challenge ? 90 : 30
const expectedAverage = classSize === 54 ? '63.13' : classSize === 90 ? '62' : '65'
const mode = 'live_adaption'
const timeout = 75000
const report = {
  utc: new Date().toISOString(),
  origin,
  mode,
  part,
  requests: [],
  checks: [],
  passed: false,
}
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH
    ? { executablePath: process.env.CHROME_PATH }
    : { channel: process.env.CHROME_CHANNEL || 'chrome' }),
})

try {
  const page = await browser.newPage({ reducedMotion: 'reduce', serviceWorkers: 'block' })
  page.setDefaultTimeout(isPublic ? 30000 : 15000)
  const health = await page.request.get(origin + '/api/health', { maxRedirects: 0 })
  assert.equal(health.status(), 200)
  const config = await health.json()
  assert(config.status === 'ok' && config.mode === mode, 'Refusing to run outside Live Adaption.')
  console.log('Verified Live Adaption at', origin, 'for', part)

  // Allow only same-origin reads and one expected synthetic POST per explicit action.
  let allowed
  const errors = []
  page.on('pageerror', () => errors.push('Uncaught page error'))
  await page.context().route('**/*', async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    let safe = url.origin === origin && !url.username && !url.password && req.method() === 'GET'
    if (req.method() === 'POST' && allowed) {
      const headers = req.headers()
      try {
        safe =
          req.url() === origin + allowed.path &&
          headers.origin === origin &&
          headers['x-lesson-mode'] === mode &&
          headers['content-type'] === 'application/json' &&
          isDeepStrictEqual(req.postDataJSON(), allowed.body)
      } catch {
        safe = false
      }
      if (safe) allowed = undefined
    }
    if (!safe) {
      errors.push('Blocked unexpected destination, mode or payload')
      return route.abort()
    }
    // Playwright normally follows redirects without re-running route handlers.
    const response = await route.fetch({ maxRedirects: 0, timeout }).catch(() => null)
    if (!response) {
      errors.push('Lesson service unreachable or timed out')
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
    await page.getByText('Live Adaption · How this demo works', { exact: true }).waitFor()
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
    report.requests.push({ path, status: response.status(), elapsedMs: Date.now() - start })
    assert.equal(response.status(), 200)
    assert.equal(allowed, undefined)
    assert.deepEqual(errors, [])
    return response.json()
  }

  async function teach(action, text, rule, topic = 'average') {
    const teaching = { topic, text }
    const preview = await post(action, '/api/interpret', teaching)
    assert(preview.rule === rule, 'Unexpected extracted rule.')
    const ids = rule === 'concat' ? ['B1'] : ['B1', 'B2']
    assert(typeof preview.proof === 'string' && preview.proof.length > 0)
    assert.deepEqual(
      preview.beliefs.map((b) => b.id),
      ids,
    )
    for (const b of preview.beliefs) assert(b.quote && text.includes(b.quote))
    const changed = rule === 'weighted' || rule === 'compare'
    if (!changed) {
      await click('Yes, test my rule')
      if (part === 'rounding') {
        await page.getByRole('spinbutton', { name: 'Class B size' }).fill('54')
      } else if (challenge) {
        await click('10')
        const control = await post('Exactly 70', '/api/exam', {
          ...teaching, rule, proof: preview.proof, class_b_size: 10,
        })
        assert.deepEqual(control.cases.map((c) => c.answer), ['70', '70'])
        assert.equal(control.blamedId, null)
        await page.getByText('Both rules give 70 for equal classes.', { exact: true }).waitFor()
        assert.equal(await page.locator('mark.blame').count(), 0)
        await click('Try another class size')
        await click('90')
        report.checks.push('equal-size-no-blame', 'reuse-confirmation')
      }
    }
    const exam = await post(
      changed ? 'Replay both cases' : topic === 'merge' ? 'Unsure' : 'Exactly 70',
      '/api/exam',
      {
        ...teaching,
        rule,
        proof: preview.proof,
        ...(challenge ? { class_b_size: classSize } : {}),
      },
    )
    assert(isDeepStrictEqual(exam.beliefs, preview.beliefs), 'Confirmed teaching changed.')
    const sorted = '[1, 2, 3, 4]'
    assert.deepEqual(
      exam.cases.map((c) => c.expected),
      topic === 'merge' ? [sorted, sorted] : ['70', expectedAverage],
    )
    assert.deepEqual(
      exam.cases.map((c) => c.answer),
      topic === 'merge'
        ? [sorted, changed ? sorted : '[1, 4, 2, 3]']
        : ['70', changed ? expectedAverage : '70'],
    )
    assert.equal(exam.diagnosis, changed ? 'verified' : 'misconception')
    assert.equal(exam.blamedId, changed ? null : ids.at(-1))
    for (const c of exam.cases) {
      assert.deepEqual([...new Set(c.steps.flatMap((s) => s.ids))], ids)
    }
    return exam
  }

  if (part === 'demo' || part === 'all' || challenge) {
    await home()
    const exam = await teach(
      'Try a 60-second demo',
      'Add both class averages, then divide by two.',
      'equal',
    )
    await page.getByText('Why did Filo get 70?', { exact: true }).waitFor()
    assert.deepEqual(await page.locator('.attempt .compare b').allTextContents(), ['70', expectedAverage])
    await click('[B1]')
    assert.equal(await page.locator('.quote mark').textContent(), exam.beliefs[0].quote)
    await click('[B2]')
    assert.equal(await page.locator('mark.blame').textContent(), exam.beliefs[1].quote)
    await click('What Filo saw')
    const shown = await page.locator('dialog').innerText()
    for (const b of exam.beliefs) assert(shown.includes(b.statement))
    assert(!shown.includes(expectedAverage) && !shown.includes('Exactly 70'))
    if (challenge) assert(shown.includes(`Class B has ${classSize} students`))
    await click('Close')
    await click('Edit my rule')
    await click('Use the demo correction')
    await teach(
      'Teach Filo',
      'Multiply each average by its class size. Add the products and divide by the total number of students.',
      'weighted',
    )
    await page.getByText('What changed for Filo?', { exact: true }).waitFor()
    assert.deepEqual(await page.locator('.replay .compare b').allTextContents(), ['70', expectedAverage])
    if (challenge) report.checks.push(`class-b-${classSize}-repair-to-${expectedAverage}`)
    await click('Try it yourself')
    await page.getByRole('spinbutton').fill('15')
    await page.getByLabel('Count each item once.').check()
    await click('Check my answer')
    await click('See my summary')
    await page.getByText('Passed independently', { exact: true }).waitFor()
    assert.equal(await page.locator('.tick').count(), 1)
    await click('Save for review')
    await click('View my progress')
    await page.reload()
    await click('My progress')
    await page.getByText('Independent', { exact: true }).first().waitFor()
    report.checks.push(
      'weighted-average',
      'citation-highlight',
      'student-input',
      'repair',
      'transfer',
      'save-reload',
    )
  }

  if (part === 'notes' || part === 'all') {
    const passage = 'A triangle has three sides.'
    const text = 'A triangle has four sides.'
    await home()
    await click('Upload notes')
    await page.getByLabel('Paste text').fill(passage)
    await click('Use these notes')
    await click('Start teaching')
    await page.getByLabel('Your explanation').fill(text)
    const review = await post('Compare with Adaption', '/api/notes/review', { text, passage })
    assert.equal(review.verdict, 'CONTRADICTED')
    assert(review.learner_quote && text.includes(review.learner_quote))
    assert(review.source_quote && passage.includes(review.source_quote))
    await page.getByText(/conflicts with/).waitFor()
    report.checks.push('notes-contradiction-with-exact-quotes')
  }
  if (part === 'merge' || part === 'all') {
    // Allow earlier requests to leave the default eight-request window.
    if (part === 'all') await new Promise((resolve) => setTimeout(resolve, 61000))
    await home()
    await page.getByRole('button', { name: /Merge sort/ }).click()
    const original = 'Put the entire left list before the right list.'
    await page.getByLabel('Your explanation').fill(original)
    await teach('Teach Filo', original, 'concat', 'merge')
    await page.getByText('Where did the merge go wrong?', { exact: true }).waitFor()
    await click('Edit my rule')
    const fixed =
      'Compare the first remaining items and take the smaller one each time. Append the remaining items when one list is empty.'
    await page.getByLabel('Your explanation').fill(fixed)
    await teach('Teach Filo', fixed, 'compare', 'merge')
    await page.getByText('What changed for Filo?', { exact: true }).waitFor()
    report.checks.push('merge-sort', 'merge-repair')
  }

  assert.deepEqual(errors, [])
  report.passed = true
  console.log('Live browser checks passed:', report.checks.join(', '))
} finally {
  await browser.close()
  if (process.env.TEST_REPORT)
    await writeFile(process.env.TEST_REPORT, JSON.stringify(report, null, 2) + '\n', { flag: 'wx' })
}
