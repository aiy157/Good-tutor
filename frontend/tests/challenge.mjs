// Run against a local Mock server hosting the frontend and /api at one origin.
import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const url = process.env.TEST_URL || 'http://127.0.0.1:8080'
assert(/^http:\/\/(?:127\.0\.0\.1|localhost|\[::1\])(?::[1-9]\d{0,4})?\/?$/.test(url))
const { origin } = new URL(url)
const out = resolve(process.env.TEST_OUTPUT || '.test-output')
await mkdir(out, { recursive: true })
const launch = process.env.CHROME_PATH
  ? { executablePath: process.env.CHROME_PATH }
  : { channel: process.env.CHROME_CHANNEL || 'chrome' }
const browser = await chromium.launch({ ...launch, headless: true })
const page = await browser.newPage({
  viewport: { width: 1440, height: 900 },
  reducedMotion: 'reduce',
  serviceWorkers: 'block',
})
page.setDefaultTimeout(7000)
const errors = []
const posts = []
page.on('pageerror', (error) => errors.push(String(error)))
const button = (name) => page.getByRole('button', { name, exact: true })
const click = (name) => button(name).click()
const size = page.getByRole('spinbutton', { name: 'Class B size' })
const wait = (text) => page.getByText(text, { exact: true }).first().waitFor()
const snap = async (name) => {
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: resolve(out, 'challenge-' + name + '.png'), fullPage: true })
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), name)
}
const demo = async () => {
  await page.goto(url)
  await click('Try a 60-second demo')
  await click('Yes, test my rule')
  assert.equal(await size.inputValue(), '30')
}
const finish = async () => {
  await click('Try it yourself')
  await page.getByRole('spinbutton').fill('15')
  await page.getByLabel('Count each item once.').check()
  await click('Check my answer')
  await click('See my summary')
  await wait('Passed independently')
}
try {
  const health = await page.request.get(origin + '/api/health', { maxRedirects: 0 })
  assert.deepEqual(await health.json(), { status: 'ok', mode: 'mock' })
  await page.context().route('**/*', async (route) => {
    const req = route.request()
    const target = new URL(req.url())
    const allowed =
      req.method() === 'POST' &&
      req.headers()['x-lesson-mode'] === 'mock' &&
      ['/api/interpret', '/api/exam'].includes(target.pathname)
    if (target.origin !== origin || (req.method() !== 'GET' && !allowed)) {
      errors.push('Blocked non-Mock request')
      return route.abort()
    }
    if (allowed) posts.push(req.postDataJSON())
    const response = await route.fetch({ maxRedirects: 0 })
    if (response.status() >= 300) {
      errors.push('Request failed or redirected')
      return route.abort()
    }
    await route.fulfill({ response })
  })
  await demo()
  for (const invalid of ['', '0', '201', '10.5', '-1']) {
    await size.fill(invalid)
    assert(await button('Unsure').isDisabled())
    await wait('Enter a whole number from 1 to 200.')
  }
  await click('90')
  assert.equal(await size.inputValue(), '90')
  assert.equal(posts.length, 1)
  assert.deepEqual(Object.keys(posts[0]).sort(), ['text', 'topic'])
  await snap('predict')
  await click('Below 70')
  await wait('You saw it coming. Which detail did Filo miss?')
  assert.deepEqual(posts.at(-1), { ...posts[0], rule: 'equal', class_b_size: 90 })
  assert.deepEqual(await page.locator('.compare b').allTextContents(), ['70', '62'])
  assert.match(await page.locator('mark.blame').innerText(), /divide by two/i)
  await snap('inspect')
  await click('What Filo saw')
  const question = await page.locator('dialog').innerText()
  assert.match(question, /Class B has 90 students/)
  assert.doesNotMatch(question, /62|Below 70/)
  await click('Close')
  await click('Edit my rule')
  await click('Use the demo correction')
  await click('Cancel')
  await click('Try another class size')
  assert.equal(await size.inputValue(), '90')
  await size.fill('54')
  await click('Back to results')
  await wait('You saw it coming. Which detail did Filo miss?')
  assert.match(await page.locator('.stage .sub').innerText(), /90 students/)
  await click('Try another class size')
  await click('10')
  await click('Exactly 70')
  await wait('Both rules give 70 for equal classes.')
  assert.equal(posts.length, 3)
  assert.deepEqual(posts.at(-1), { ...posts[0], rule: 'equal', class_b_size: 10 })
  assert.equal(await page.locator('.node.gray').count(), 1)
  assert.equal(await page.locator('mark.blame').count(), 0)
  await click('Try another class size')
  await size.fill('1')
  await wait('What changes when one class shrinks?')
  await click('Above 70')
  await wait('You saw it coming. Which detail did Filo miss?')
  await wait('78.18')
  await click('Try another class size')
  await size.fill('54')
  await click('Unsure')
  await wait('Should both classes count equally?')
  assert.match(await page.locator('.checked-sum').innerText(), /≈ 63\.13/)
  await click('Edit my rule')
  await click('Use the demo correction')
  await click('Teach Filo')
  await click('Replay both cases')
  await wait('I counted all 64 students this time!')
  assert.deepEqual(await page.locator('.compare b').allTextContents(), ['70', '63.13'])
  assert.deepEqual(
    posts.slice(-3).map((x) => x.class_b_size),
    [54, undefined, 54],
  )
  await snap('replay')
  await click('Inspect this attempt')
  await click('Try another class size')
  await size.fill('200')
  assert(await button('Below 70').isEnabled())
  await click('Back to results')
  await wait('Filo solved both cases.')
  assert.deepEqual(await page.locator('.compare b').allTextContents(), ['63.13', '63.13'])
  await finish()
  await wait('Group size accounted for')
  await wait('1/2 → 2/2')
  await click('Save for review')
  await click('View my progress')
  assert.match(await page.locator('.saved-details').innerText(), /Class B · 54 students/)
  console.log(
    'Challenge controls, payload isolation, trace, shrink, tie rounding and replay passed.',
  )

  await page.setViewportSize({ width: 390, height: 844 })
  await demo()
  await click('190')
  await snap('phone')
  await click('Below 70')
  await wait('61')
  await snap('phone-inspect')
  await click('Try another class size')
  await click('30')
  await click('Exactly 70')
  await wait('Why did Filo get 70?')
  assert.deepEqual(posts.at(-1), { ...posts[0], rule: 'equal' })
  await click('Try another class size')
  await click('10')
  await click('Exactly 70')
  await finish()
  await wait('Equal sizes only · Weighting untested')
  await click('Save for review')
  await click('View my progress')
  const record = await page.evaluate(
    () => JSON.parse(localStorage.getItem('blankslate:progress:v1'))[0],
  )
  assert.equal(record.verified, false)
  assert.equal(record.result, 'Independent')
  assert.deepEqual(errors, [])
  console.log('Mobile, restoring defaults, equal-size control and independent transfer passed.')
} catch (error) {
  console.error(await page.locator('body').innerText(), errors)
  await page.screenshot({ path: resolve(out, 'challenge-failed.png'), fullPage: true })
  throw error
} finally {
  await browser.close()
}
