// Browser-only API fixtures. No network requests to a live model.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'

const url = new URL(process.env.TEST_URL || 'http://127.0.0.1:8080')
assert.equal(url.hostname, '127.0.0.1')
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH
    ? { executablePath: process.env.CHROME_PATH }
    : { channel: process.env.CHROME_CHANNEL || 'chrome' }),
})
async function testMode(mode) {
  const local = mode === 'local_ollama'
  const compareLabel = local ? 'Compare with Qwen3' : 'Compare with Adaption'
  const page = await browser.newPage()
  page.setDefaultTimeout(12000)
  const posts = []
  const errors = []
  page.on('pageerror', (error) => errors.push(String(error)))
  const text = 'A triangle has four sides.'
  const passage = 'A triangle has three sides.'
  let offline = false
  await page.route('**/api/**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (path === '/api/health')
      return route.fulfill({ json: { status: 'ok', mode, model: local ? 'qwen3:8b' : undefined } })
    posts.push([path, req.headers()['x-lesson-mode'], req.postDataJSON()])
    if (offline) return route.fulfill({ status: 503, json: { detail: 'Unavailable' } })
    if (path === '/api/notes/review')
      return route.fulfill({
        json: { verdict: 'CONTRADICTED', learner_quote: text, source_quote: passage },
      })
    if (path === '/api/interpret')
      return route.fulfill({
        json: {
          rule: 'equal',
          proof: 'frozen-preview',
          beliefs: [
            { id: 'B1', statement: 'Add both class averages.', quote: 'Add both class averages' },
            { id: 'B2', statement: 'Divide the sum by two.', quote: 'divide by two' },
          ],
        },
      })
    return route.fulfill({ status: 409, json: { detail: 'Expired preview' } })
  })
  const click = (name) => page.getByRole('button', { name, exact: true }).click()
  async function startRecall(selection) {
    await page.goto(url.href)
    await click('Upload notes')
    await page.getByLabel('Paste text').fill(selection)
    await click('Use these notes')
    await click('Start teaching')
    await page.getByLabel('Your explanation').fill(text)
  }
  await startRecall(passage)
  await page
    .getByText(local ? /using Qwen3 on this computer/ : /Compare sends your explanation/)
    .waitFor()
  if (local) {
    assert(!/Adaption/.test(await page.locator('body').innerText()))
    await page.getByLabel('Your explanation').fill('ก'.repeat(2001))
    assert(await page.getByRole('button', { name: compareLabel }).isDisabled())
    await page.getByLabel('Your explanation').fill(text)
  }
  assert.equal(posts.length, 0)
  await click(compareLabel)
  await page.getByText(/conflicts with/).waitFor()
  assert.deepEqual(posts, [['/api/notes/review', mode, { text, passage }]])
  await page.goto(url.href)
  await click(local ? 'Try the Qwen3 demo' : 'Try a 60-second demo')
  await click('Yes, test my rule')
  await click('Exactly 70')
  await page.getByText(/Review your explanation again/).waitFor()
  assert.equal(posts.length, 3)
  assert.deepEqual(posts[1], [
    '/api/interpret',
    mode,
    {
      topic: 'average',
      text: 'Add both class averages, then divide by two.',
    },
  ])
  assert.deepEqual(posts[2], [
    '/api/exam',
    mode,
    {
      ...posts[1][2],
      rule: 'equal',
      proof: 'frozen-preview',
    },
  ])
  assert.equal(await page.getByLabel('Your explanation').inputValue(), posts[1][2].text)
  if (local) {
    await page.getByLabel('Your explanation').fill('ก'.repeat(2001))
    assert(await page.getByRole('button', { name: 'Teach Filo' }).isDisabled())
    await page.getByLabel('Your explanation').fill('ก'.repeat(2000))
    offline = true
    await click('Teach Filo')
    await page.getByText(/Check that Ollama is running/).waitFor()
    assert.equal(await page.getByLabel('Your explanation').inputValue(), 'ก'.repeat(2000))
    assert.equal(posts.length, 4)
    await startRecall('ก'.repeat(2001))
    await page.getByText(/Over 2,000 characters selected/).waitFor()
    await click('Compare with my notes')
    await page.getByText('ก'.repeat(2001)).waitFor()
    assert.equal(posts.length, 4)
  }
  assert.deepEqual(errors, [])
  await page.close()
  console.log(
    mode +
      ' fixtures passed. Opt-in disclosure, passage separation, signed preview relay and stale-state recovery.',
  )
}
try {
  await testMode('live_adaption')
  await testMode('local_ollama')
} finally {
  await browser.close()
}
