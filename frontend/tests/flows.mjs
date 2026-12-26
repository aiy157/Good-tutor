// Mock only. The public Vercel deployment requires an explicit --public opt-in.
import { chromium } from 'playwright-core'
import { mkdir, access } from 'node:fs/promises'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const args = process.argv.slice(2)
const isPublic = args.length === 1 && args[0] === '--public'
assert(!args.length || isPublic, 'Usage: node frontend/tests/flows.mjs [--public]')
assert(!isPublic || !process.env.TEST_URL, 'Unset TEST_URL before using --public.')
const url = isPublic
  ? 'https://blankslate-filo.vercel.app/?practice=1'
  : process.env.TEST_URL || 'http://127.0.0.1:8080'
assert(
  isPublic || /^http:\/\/(?:127\.0\.0\.1|localhost|\[::1\])(?::[1-9]\d{0,4})?\/?$/.test(url),
  'Mock tests require a loopback HTTP server.',
)
const { origin } = new URL(url)
const out = resolve(isPublic ? '.test-output/public-vercel' : process.env.TEST_OUTPUT || '.test-output')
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
page.setDefaultTimeout(isPublic ? 20000 : 5500)
const errors = []
const posts = []
page.on('pageerror', (error) => errors.push(String(error)))
const btn = (name) => page.getByRole('button', { name, exact: typeof name === 'string' })
const click = (name) => btn(name).click()
const text = (value) => page.getByText(value, { exact: true }).first().waitFor()
const snap = async (name) => {
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: resolve(out, name + '.png'), fullPage: true })
  const width = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  assert(width <= 1, 'overflow on ' + name + ': ' + width)
}
const home = async () => {
  await page.goto(url)
  await text('What will you teach me?')
  if (isPublic) await text('Mock · How this demo works')
}
async function teach(value) {
  await page.getByLabel('Your explanation').fill(value)
  await click('Teach Filo')
  await click('Yes, test my rule')
}
try {
  const healthPath = isPublic ? '/api/health?practice=1' : '/api/health'
  const health = await page.request.get(origin + healthPath, { maxRedirects: 0 })
  assert.equal(health.status(), 200, 'Mock health check failed.')
  const config = await health.json()
  assert(config.status === 'ok' && config.mode === 'mock', 'Refusing to run outside Mock mode.')
  console.log('Verified Mock mode at ' + url)
  await page.context().route('**/*', async (route) => {
    const req = route.request()
    const target = new URL(req.url())
    const mockPost =
      req.method() === 'POST' &&
      req.headers()['x-lesson-mode'] === 'mock' &&
      ['/api/interpret', '/api/exam'].includes(target.pathname)
    if (target.origin !== origin || (req.method() !== 'GET' && !mockPost)) {
      errors.push('Blocked unexpected destination, method or lesson mode')
      return route.abort()
    }
    if (mockPost) {
      const body = req.postDataJSON()
      if (
        !Object.keys(body).every((k) => ['topic', 'text', 'rule'].includes(k)) ||
        JSON.stringify(body).includes('CANARY235')
      ) {
        errors.push('Blocked unexpected Mock payload')
        return route.abort()
      }
      posts.push(body)
    }
    // Redirected requests can bypass Playwright route handlers.
    const response = await route.fetch({ maxRedirects: 0 }).catch(() => null)
    if (!response || (response.status() >= 300 && response.status() < 400)) {
      errors.push('Mock server unreachable or redirected')
      return route.abort()
    }
    await route.fulfill({ response })
  })
  await home()
  await snap('library')
  await click('Try a 60-second demo')
  await text('Did I get this right?')
  await snap('teach')
  await click('Yes, test my rule')
  await snap('predict')
  await click('Exactly 70')
  await text('Why did Filo get 70?')
  await snap('inspect')
  await click('[B2]')
  assert.match(await page.locator('mark.blame').innerText(), /divide by two/i)
  await click('What Filo saw')
  assert(!(await page.locator('dialog').innerText()).includes('65'))
  await click('Close')
  await click('Edit my rule')
  await click('Use the demo correction')
  await click('Teach Filo')
  await click('Replay both cases')
  await text('What changed for Filo?')
  await snap('replay')
  await click('Try it yourself')
  await snap('transfer')
  await page.getByRole('spinbutton').fill('15')
  await page.getByLabel('Count each item once.').check()
  await click('Check my answer')
  await click('See my summary')
  await text('Passed independently')
  assert.equal(await page.locator('.tick').count(), 1)
  await snap('summary')
  await click('Save for review')
  await click('View my progress')
  await snap('history')
  await page.reload()
  await click('My progress')
  await text('Independent')
  await click('Remove')
  await click('Remove lesson')
  await text('Your notebook is empty')
  console.log('Demo, tracing, replay, transfer, save and removal passed.')
  await home()
  await click(/Merge sort/)
  await teach('Concatenate left then right.')
  await click('Unsure')
  await text('Where did the merge go wrong?')
  await snap('merge')
  await click('Edit my rule')
  await page
    .getByLabel('Your explanation')
    .fill('Compare the first elements, take the smaller and append the rest.')
  await click('Teach Filo')
  await click('Replay both cases')
  await text('What changed for Filo?')
  await click('Try it yourself')
  await click('Get a hint')
  await page.getByRole('spinbutton').fill('2')
  await page.getByLabel('Compare the two remaining front values.').check()
  await click('Check my answer')
  await click('See my summary')
  await text('Passed with help')
  assert.equal(await page.locator('.tick').count(), 0)
  await click('Try a fresh problem')
  await page.getByRole('spinbutton').fill('4')
  await page.getByLabel('Compare the two remaining front values.').check()
  await click('Check my answer')
  await click('See my summary')
  await text('Passed independently')
  console.log('Merge, assistance and fresh transfer passed.')
  await home()
  await click(/Weighted average/)
  await teach('I know that there are two groups.')
  await click('Unsure')
  await text('Where did Filo get stuck?')
  assert.equal(await page.locator('mark.blame').count(), 0)
  await home()
  await click('Upload notes')
  await page.getByLabel('Paste text').fill('Class average. CANARY235. A class of ten scored 80.')
  await click('Use these notes')
  await click('Start teaching')
  await teach('เอาคะแนนเฉลี่ยของทั้งสองห้องมาบวกกัน แล้วหารสอง')
  await click('Below 70')
  await text('Insufficient evidence')
  await click('Explain beyond my lecture')
  await text('Beyond Your Lecture')
  await snap('coach')
  await click('Teach it in my words')
  await text('Revise your explanation')
  assert(!JSON.stringify(posts).includes('CANARY235'))
  assert(posts.every((p) => Object.keys(p).every((k) => ['topic', 'text', 'rule'].includes(k))))
  console.log('Abstention, Thai teaching, optional Coach and input isolation passed.')
  for (const [file, lesson] of [
    ['weighted-average.pdf', 'Weighted average'],
    ['merge-sort.pptx', 'Merge sort'],
  ]) {
    const path = resolve('frontend/tests/fixtures', file)
    await access(path)
    await home()
    await click('Upload notes')
    await page.locator('input[type=file]').setInputFiles(path)
    await text('Choose a topic')
    await page.getByText(/A possible rule was found/).waitFor()
    assert.equal(await page.getByRole('radio', { name: new RegExp(lesson) }).isChecked(), true)
    await snap(file)
    await click('Start teaching')
    await page.getByLabel('Your explanation').waitFor()
    console.log('Import passed: ' + file)
  }
  await home()
  await click('Upload notes')
  await page.getByLabel('Paste text').fill('The solar system contains planets.')
  await click('Use these notes')
  await click('Start teaching')
  await page.getByLabel('Your explanation').fill('Planets orbit our Sun.')
  await click('Compare with my notes')
  await text('The solar system contains planets.')
  await page.setViewportSize({ width: 390, height: 844 })
  await home()
  await snap('phone')
  await click('Try a 60-second demo')
  await text('Did I get this right?')
  await snap('phone-teach')
  await click('Yes, test my rule')
  await click('Above 70')
  await text('Why did Filo get 70?')
  await snap('phone-inspect')
  assert.deepEqual(errors, [])
  console.log('Ungraded recall and mobile layouts passed.')
} catch (e) {
  console.error(await page.locator('body').innerText(), errors)
  await page.screenshot({ path: resolve(out, 'failed.png'), fullPage: true })
  throw e
} finally {
  await browser.close()
}
