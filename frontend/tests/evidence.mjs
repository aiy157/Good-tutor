// Run after a production build. Both the static server and health fixture stay local.
import assert from 'node:assert/strict'
import { mkdir, readFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const out = resolve('.test-output/evidence')
await mkdir(out, { recursive: true })
const build = resolve(process.env.EVIDENCE_BUILD || 'frontend/dist')
await readFile(resolve(build, 'index.html'))
const evidence = async (file) =>
  JSON.parse(await readFile('adaption_pipeline/evidence/' + file, 'utf8'))
const validation = await evidence('gemma-base-20261227.json')
const result = await evidence('gemma-result.json')
const dataset = await evidence('gemma-sft-manifest.json')
assert.equal(validation.model, 'gemma-4-31b-it')
assert.equal(validation.replies, validation.planned_calls)
assert.equal(validation.replies, validation.metrics.all_three_passed.denominator * 3)
assert.deepEqual(Object.keys(validation.by_language).sort(), ['en', 'th'])
assert.equal(result.model, 'google/gemma-4-31B-it')
assert.equal(result.status, 'succeeded')
assert.equal(result.best_hyperparams.training_type, 'lora')
assert.equal(result.training_method, 'instruction')
assert.equal(dataset.origin, 'synthetic')
const expectedScores = [
  validation.metrics.valid_solve_accuracy,
  validation.metrics.counterfactual_obedience_rate,
  validation.metrics.strict_stuck_rate,
  validation.metrics.all_three_passed,
].map((metric) => metric.numerator + '/' + metric.denominator)
const findings = await readFile('adaption_pipeline/evidence/base-findings.md', 'utf8')
const expectedRows = [
  'Valid answer and ordered citations',
  'Followed the changed rule with citations',
  'Correct STUCK on missing teaching',
  'Passed all three variants of a question',
].flatMap((label) => {
  const line = findings.split('\n').find((row) => row.startsWith('| ' + label + ' |'))
  assert(line, 'Missing row in the baseline report: ' + label)
  return line.match(/\d+\/40/g)
})
const report = JSON.parse(
  await readFile('adaption_pipeline/evidence/adaption-probe-20261224.json', 'utf8'),
)
const pair = report.attempts.filter((a) => a.group === 'median-1' && a.route === 'structured')
const answer = (name) => JSON.parse(pair.find((a) => a.condition === name).raw)
assert.equal(answer('named').status, 'STUCK')
assert.equal(answer('neutral').answer, '19')
assert.deepEqual(
  answer('neutral').steps.map((s) => s.ids),
  [['B4'], ['B4']],
)
const launch = process.env.CHROME_PATH
  ? { executablePath: process.env.CHROME_PATH }
  : { channel: process.env.CHROME_CHANNEL || 'chrome' }
const browser = await chromium.launch({ ...launch, headless: true })
const server = await preview({
  configFile: false,
  root: resolve('frontend'),
  build: { outDir: build },
  preview: { host: '127.0.0.1', port: 0 },
})
const origin = 'http://127.0.0.1:' + server.httpServer.address().port
const errors = []
try {
  for (const [width, height] of [
    [1440, 900],
    [390, 844],
    [320, 640],
  ]) {
    const page = await browser.newPage({
      viewport: { width, height },
      reducedMotion: 'reduce',
      serviceWorkers: 'block',
    })
    page.on('pageerror', (e) => errors.push(e.message))
    await page.route('**/*', async (route) => {
      const req = route.request()
      const url = new URL(req.url())
      if (url.origin !== origin || req.method() !== 'GET') {
        errors.push('Unexpected request')
        return route.abort()
      }
      if (url.pathname === '/api/health')
        return route.fulfill({ json: { status: 'ok', mode: 'mock' } })
      return route.continue()
    })
    await page.goto(origin)
    await page.evaluate(() => document.fonts.ready)
    const trigger = page.getByRole('button', { name: 'AI Evidence', exact: true })
    const dialog = page.getByRole('dialog', { name: 'AI Evidence' })
    const snap = async (stage) => {
      await page.screenshot({ path: resolve(out, width + '-' + stage + '.png') })
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    }
    await snap('library')
    await trigger.click()
    await dialog.waitFor()
    assert(await dialog.evaluate((d) => d.scrollWidth <= d.clientWidth))
    await snap('dialog')
    const scores = dialog.locator('.study-validation')
    assert.deepEqual(await scores.locator('li b').allTextContents(), expectedScores)
    const scoresText = await scores.innerText()
    assert.match(scoresText, /Deployed base model.*Gemma 4 31B Instruct/s)
    assert(scoresText.includes(validation.replies + ' English and Thai cases'))
    assert(
      scoresText.includes(
        'answered ' + validation.metrics.knowledge_leakage_rate.numerator + ' times',
      ),
    )
    assert(
      scoresText.includes(
        'stopped ' + validation.metrics.false_abstention_rate.numerator + ' times',
      ),
    )
    const training = await dialog.locator('.study-training').innerText()
    assert.match(training, /Training complete.*Adaption AutoScientist/s)
    assert(training.includes(dataset.rows.toLocaleString('en-US') + ' synthetic examples'))
    assert(training.includes(result.iterations_completed + ' LoRA SFT iteration'))
    assert(training.includes((result.best_win_rate * 100).toFixed(2) + '%'))
    assert.match(training, /internal win rate against base Gemma.*hosted version/s)
    assert(training.includes(result.target_win_rate * 100 + '%'))
    assert(
      (await dialog.locator('.study-validation a').getAttribute('href')).endsWith(
        '/gemma-validation.md',
      ),
    )
    assert(
      (await dialog.getByRole('link', { name: 'Run result' }).getAttribute('href')).endsWith(
        '/gemma-result.json',
      ),
    )
    assert(
      (await dialog.getByRole('link', { name: 'Training report' }).getAttribute('href')).endsWith(
        '/gemma-sft.md',
      ),
    )
    if (width === 1440) {
      const results = await dialog.locator('.study-results').boundingBox()
      assert(results.y + results.height < height * 0.95, 'Keep both results in view')
      const heightNeeded = await dialog.evaluate((d) => Math.ceil((d.scrollHeight + 2) / 0.9))
      await page.setViewportSize({ width, height: heightNeeded })
      await page.screenshot({ path: resolve(out, 'gallery.png') })
      await page.setViewportSize({ width, height })
    }
    assert.equal(await dialog.locator('mark').textContent(), 'median')
    assert.match(await dialog.innerText(), /STUCK/)
    const neutral = dialog.getByRole('button', { name: /requested/ })
    await neutral.press('Enter')
    assert.equal(await neutral.getAttribute('aria-pressed'), 'true')
    assert.equal(await dialog.locator('mark').textContent(), 'requested')
    assert.match(await dialog.innerText(), /selected 19 and cited B4/)
    await dialog.locator('summary').click()
    assert.deepEqual(await dialog.locator('tbody td').allTextContents(), expectedRows)
    assert.match(await dialog.innerText(), /17\/32/)
    assert.match(await dialog.innerText(), /19\/32/)
    await dialog.getByText('Live app checks').scrollIntoViewIfNeeded()
    for (const link of await dialog.getByRole('link').all()) {
      const path = await link.getAttribute('href')
      const prefix = 'https://github.com/aiy157/Good-tutor/blob/main/'
      assert(path.startsWith(prefix))
      await readFile(path.slice(prefix.length).split('#')[0])
    }
    assert(await dialog.evaluate((d) => d.scrollWidth <= d.clientWidth))
    await snap('details')
    await page.keyboard.press('Escape')
    await dialog.waitFor({ state: 'hidden' })
    await page.locator('.evidence-open:focus').waitFor({ timeout: 1500 })
    await trigger.click()
    await dialog.getByRole('button', { name: 'Close' }).click()
    await dialog.waitFor({ state: 'hidden' })
    await page.locator('.evidence-open:focus').waitFor({ timeout: 1500 })
    await page.close()
    console.log('AI Evidence passed at ' + width + 'px.')
  }
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
  await server.close()
}
