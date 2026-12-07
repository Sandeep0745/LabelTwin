/* Run through test_browser_release.py against its disposable database. */
const { chromium } = require(process.env.PLAYWRIGHT_CORE_PATH || 'playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const [origin, output] = process.argv.slice(2)
const password = 'local-test-password'
const button = (page, name) => page.getByRole('button', {name, exact: true})

async function actor(browser, role) {
  const page = await browser.newPage()
  await page.goto(origin + '/#impact')
  await page.getByLabel('Demo user').selectOption(role)
  await page.getByLabel('Password', {exact: true}).fill(password)
  await button(page, 'Sign in').click()
  await button(page, 'Sign out').waitFor()
  return page
}

async function action(page, endpoint, click, expected = 200) {
  const pending = page.waitForResponse(r => r.url().endsWith(endpoint) && r.request().method() === 'POST')
  await click()
  const response = await pending
  assert.equal(response.status(), expected, await response.text())
  return response
}

async function run() {
  const browser = await chromium.launch({executablePath: process.env.CHROME_EXECUTABLE, args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']})
  try {
    const engineer = await actor(browser, 'engineer')
    const ra = await actor(browser, 'ra')
    const qa = await actor(browser, 'qa')
    const product = engineer.getByLabel('Product family')
    const sku = engineer.getByLabel('SKU', {exact:true})
    await product.selectOption('CVC-7020')
    const compare = () => action(engineer, '/changes/sku-proposals',
      () => button(engineer, 'Compare sibling pouches').click(), 201)
    await compare()
    const siblings = engineer.getByLabel('Existing pouch to compare')
    assert.match(await siblings.locator('option:checked').textContent(), /CVC-7020-20-1L.*2\/3/)
    await engineer.waitForFunction(() => {
      const proofs = [...document.querySelectorAll('img[alt^="Pouch proof for"]')]
      return proofs.length === 2 && proofs.every(image => image.naturalWidth > 0)
    })
    await siblings.selectOption('3')
    assert.match(await siblings.locator('option:checked').textContent(), /0\/3/)
    await engineer.getByLabel('Length (cm)').selectOption('15')
    assert.equal(await siblings.count(), 0)
    await compare()
    assert.match(await siblings.locator('option:checked').textContent(), /CVC-7020-15-1L.*2\/3/)
    for (const id of ['WR-83', 'CVC-7020', 'WR-83']) {
      await product.selectOption(id)
      const selected = id === 'WR-83' ? 'WR-83-S' : 'CVC-7020-20-3L'
      await sku.selectOption(selected)
      const options = await sku.locator('option').evaluateAll(nodes => nodes.map(n => n.value))
      assert.ok(options.every(v => v === 'all' || v.startsWith(id + '-')))
      const r = await action(engineer, '/changes/simulate', () => button(engineer,'Simulate').click(),201)
      assert.equal(r.request().postDataJSON().product_id,id)
      const data = await r.json()
      assert.equal(data.variant_count,id === 'WR-83' ? 16 : 32)
      assert.ok(data.affected.length && data.affected.every(v => v.variant_id.startsWith(selected + ':')))
    }
    await engineer.getByText('8 of 16 variants affected').waitFor()
    await engineer.getByText(/Barcode batch\/lot/).first().waitFor()
    await engineer.getByText(/Printed symbol.*LOT_NUMBER/).first().waitFor()
    await engineer.getByText(/Printed text.*LOT_NUMBER/).first().waitFor()
    await button(engineer,'Commit impact (open ECO)').click()
    const response = await action(engineer, '/draft-labels', () => button(engineer,'Draft labels for affected variants').click(),201)
    const drafts = await response.json()
    assert.equal(drafts.revisions.length,8)
    for (const [index, draft] of drafts.revisions.entries()) {
      const rid = draft.revision_id
      await engineer.goto(origin + '/#studio?rev=' + rid)
      await engineer.getByAltText('Rendered label artwork').waitFor()
      await engineer.waitForFunction(() => document.querySelector('img[alt="Rendered label artwork"]')?.naturalWidth > 0)
      assert.equal(await engineer.getByLabel('Variant', {exact:true}).inputValue(),draft.variant_id)
      await engineer.getByRole('link',{name:/Verify/}).click()
      await action(engineer, '/verify', () => button(engineer,'Verify').click())
      await engineer.goto(origin + '/#review?rev=' + rid)
      await engineer.getByText(/Release gate: blocked/).waitFor()
      assert.equal(await button(engineer,'Release (gate-checked)').count(),0)
      const refusal = await engineer.evaluate(async id => {
        const response = await fetch('/api/v1/labels/' + encodeURIComponent(id) + '/release', {
          method:'POST', headers:{'X-LabelTwin-CSRF':'1','Idempotency-Key':crypto.randomUUID()}
        })
        return [response.status, (await response.json()).error?.code]
      }, rid)
      assert.deepEqual(refusal, [409,'GATE_BLOCKED'])
      for (const [page, stage] of [[ra,'PENDING_QA'],[qa,'APPROVED']]) {
        await page.goto(origin + '/#review?rev=' + rid)
        await page.reload()
        await page.getByLabel('Reason').fill('Reviewed printed lot change')
        await page.getByLabel('Re-enter password').fill(password)
        const r = await action(page,'/decision',() => button(page,'Sign').click())
        assert.equal((await r.json()).status,stage)
      }
    }
    // ADR-037: pack levels of one SKU release together, so release once every draft is signed.
    const releasedIds = new Set()
    let releases = 0
    for (const [index, draft] of drafts.revisions.entries()) {
      const rid = draft.revision_id
      await qa.goto(origin + '/#review?rev=' + rid)
      await qa.reload()
      if (!releasedIds.has(rid)) {
        const released = await (await action(qa,'/release',() => button(qa,'Release (gate-checked)').click())).json()
        for (const id of [rid, ...released.released_with]) releasedIds.add(id)
        releases += 1
        assert.equal(released.change_released, releasedIds.size === drafts.revisions.length)
      }
      const pending = qa.waitForEvent('download')
      await qa.getByRole('link',{name:'Download evidence pack'}).click()
      await (await pending).saveAs(path.join(output,`pack-${index}.zip`))
    }
    assert.equal(releasedIds.size, drafts.revisions.length)
    assert.ok(releases >= 1 && releases <= drafts.revisions.length)
    await engineer.goto(origin + '/#impact')
    await product.selectOption('CVC-7020')
    await compare()
    await engineer.getByRole('link',{name:'Compare designs in Label Studio'}).click()
    await engineer.getByRole('radio',{name:'Use family recommendation'}).check()
    const designUrl = engineer.url()
    await engineer.getByLabel('Selection reason').fill('Inspect the larger gauge on the new pouch only')
    const chosen = await action(engineer,'/designs/select',
      () => button(engineer,'Select design and create drafts').click())
    const choice = await chosen.json()
    assert.equal(choice.reopened,0)
    assert.equal(choice.revisions.length,1)
    const selected = choice.revisions[0]
    await engineer.getByRole('link',{name:'Verify artwork'}).click()
    const checked = await action(engineer,'/verify',() => button(engineer,'Verify').click())
    assert.equal((await checked.json()).artifact_hash,choice.accepted_hashes[selected.variant_id])
    for (const page of [ra,qa]) {
      await page.goto(origin + '/#review?rev=' + selected.revision_id)
      await page.reload()
      await page.getByLabel('Reason').fill('Reviewed selected pouch design')
      await page.getByLabel('Re-enter password').fill(password)
      await action(page,'/decision',() => button(page,'Sign').click())
    }
    await action(qa,'/release',() => button(qa,'Release (gate-checked)').click())
    await engineer.goto(origin + '/#line')
    async function issue(variant) {
      await engineer.getByLabel('Pack (label)').selectOption(variant)
      const response = await action(engineer, '/work-orders', () => button(engineer,'Issue work order').click(),201)
      return response.json()
    }
    const pouchOrder = await issue(selected.variant_id)
    assert.equal(pouchOrder.expected_revision_id,selected.revision_id)
    const cartonOrder = await issue('CVC-7020-20-1L:shelf:US-en')
    const operator = await actor(browser,'operator')
    await operator.goto(origin + '/#line')
    async function printOrder(order, name) {
      await operator.getByRole('button',{name:new RegExp(order.work_order_id)}).click()
      const link = operator.getByRole('link',{name:'Open print job (PDF)'})
      await operator.waitForFunction(id => document.querySelector('a[href*="print-job.pdf"]')?.href.includes(id), order.work_order_id)
      const pdf = await operator.request.get(await link.getAttribute('href').then(h => new URL(h,origin).href))
      assert.ok(pdf.ok())
      const file = path.join(output,name)
      await fs.writeFile(file,await pdf.body())
      return file
    }
    const pouch = await printOrder(pouchOrder,'9fr-job.pdf')
    const scan = await action(operator,'/scan',() => operator.getByLabel('Scan pack file').setInputFiles(pouch))
    assert.equal((await scan.json()).outcome,'ACCEPT')
    await operator.getByText('ACCEPT: pack matches the work order and current revision').waitFor()
    const carton = await printOrder(cartonOrder,'7fr-carton.pdf')
    await button(operator,'Open camera').click()
    for (const [label,name] of [['Capture pouch','pouch'],['Capture carton','carton'],['Capture token','mock_product']]) {
      await button(operator,label).click()
      const link=operator.getByRole('link',{name:'Save '+name+'-camera.png'})
      const download=operator.waitForEvent('download')
      await link.click()
      const target=path.join(output,name+'-camera.png')
      await (await download).saveAs(target)
      assert.equal((await fs.readFile(target)).subarray(0,8).toString('hex'),'89504e470d0a1a0a')
    }
    await button(operator,'Close camera').click()
    await operator.getByLabel('Carton scan').setInputFiles(carton)
    const outcomes = []
    for (const [file, token, reasons] of [
      ['7fr-proof.pdf','7fr-token.png',[]],
      ['7fr-proof.pdf','9fr-token.png',['MOCK_PRODUCT_SKU_MISMATCH']],
      ['9fr-job.pdf','9fr-token.png',['POUCH_GAUGE_MISMATCH','POUCH_GTIN_MISMATCH','MOCK_PRODUCT_SKU_MISMATCH','POUCH_REVISION_NOT_CURRENT']],
    ]) {
      await operator.getByLabel('Pouch scan').setInputFiles(path.join(output,file))
      await operator.getByLabel('Mock product token').setInputFiles(path.join(output,token))
      const resp = await action(operator,'/identity-scan',() => button(operator,'Check identity').click())
      const result = await resp.json()
      assert.deepEqual(result.reasons.slice().sort(),reasons.slice().sort())
      const verdict = reasons.length ? 'HOLD' : 'ACCEPT'
      assert.equal(result.outcome,verdict)
      const panel = operator.getByRole('status').filter({hasText:'mock product, printed gauge'})
      await panel.getByText(verdict,{exact:true}).waitFor()
      for (const reason of reasons) await panel.getByText(reason.replaceAll('_',' ').toLowerCase(),{exact:true}).waitFor()
      outcomes.push(result)
    }
    await fs.writeFile(path.join(output,'operator-results.json'),JSON.stringify(outcomes,null,2))
    await qa.goto(origin + '/#review?rev=' + cartonOrder.expected_revision_id)
    await qa.reload()
    const cartonPack = qa.waitForEvent('download')
    await qa.getByRole('link',{name:'Download evidence pack'}).click()
    await (await cartonPack).saveAs(path.join(output,'carton-pack.zip'))
    await qa.goto(origin + '/#review?rev=' + selected.revision_id)
    await qa.reload()
    const designPack = qa.waitForEvent('download')
    await qa.getByRole('link',{name:'Download evidence pack'}).click()
    await (await designPack).saveAs(path.join(output,'design-pack.zip'))
    await engineer.goto(designUrl)
    await engineer.getByText('Selected: Family recommendation').waitFor()
    await fs.writeFile(path.join(output,'release.json'),JSON.stringify({
      change:drafts.change_id,revisions:drafts.revisions.map(r => r.revision_id)
    }))
  } finally { await browser.close() }
}
run().catch(error => { console.error(error); process.exitCode=1 })
