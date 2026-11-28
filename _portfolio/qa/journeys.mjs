import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { chromium } from 'playwright';

const [stage, origin, output] = process.argv.slice(2);
const { person: { recruiting_email: recruitingEmail } } =
  JSON.parse(await readFile(new URL('../content.json', import.meta.url), 'utf8'));
const browser = await chromium.launch({ channel: 'chrome' });
const desktop = await browser.newContext({ viewport: {width: 1440, height: 900}, acceptDownloads: true });
const mobile = await browser.newContext({ viewport: {width: 375, height: 812}, reducedMotion: 'reduce' });
const page = await desktop.newPage();
const phone = await mobile.newPage();
page.setDefaultTimeout(6000);
phone.setDefaultTimeout(6000);

const visible = async locator => { await locator.waitFor({state:'visible'}); };
const heading = (target, name) => target.getByRole('heading', {name, exact: true}).first();
const link = (target, name) => target.getByRole('link', {name, exact: true}).first();
const open = async (target, route = '/') => {
  const response = await target.goto(origin + route, {waitUntil:'domcontentloaded'});
  assert.equal(response.status(), 200);
};
const viewDocument = async (target, control, route, title) => {
  assert.equal(await control.getAttribute('href'), route);
  assert.equal(await control.getAttribute('download'), null);
  await control.click();
  await target.waitForURL(origin + route);
  await visible(heading(target, title));
  await visible(target.locator('.document-body'));
};
const journeys = [];
async function check(name, steps, action) {
  try {
    const details = await action();
    journeys.push({name, steps, status: 'pass', details});
  } catch (error) {
    journeys.push({name, steps, status: 'fail', details: error.message});
  }
}
function baseline(name, status, steps, details) { journeys.push({name, status, steps, details}); }

try {
  if (stage === 'before') {
    await open(page);
    await visible(heading(page, 'Steven Di Jorio'));
    baseline('Professional identity', 'partial', 0, 'Name is visible. Hero leads with outdated fellowship positioning and informal branding.');
    await link(page, 'View Research').click();
    await visible(heading(page, 'CURE Undergraduate Research Fellow'));
    baseline('Featured research accomplishment', 'pass', 1, 'Research anchor lands on the CURE fellowship and its project image.');
    assert.equal(await page.locator('a[href*="doi.org"],a[href*="ieeexplore.ieee.org"]').count(), 0);
    baseline('Published paper', 'fail', null, 'No publication navigation or IEEE/DOI link.');
    baseline('Individual research contribution', 'partial', 1, 'Fellowship bullets detail some work; there is no structured case study distinguishing individual and team outcomes.');
    await page.locator('header a[href="#projects"]').first().click();
    await visible(heading(page, 'Projects & Initiatives'));
    baseline('Engineering project', 'partial', 1, 'Projects anchor works, with a brief imaging software description. No substantial hardware or device case study.');
    await page.locator('header a[href="#resume"]').first().click();
    await visible(heading(page, 'Key Skills'));
    baseline('Demonstrated competencies', 'partial', 1, 'Skill tags are visible without direct links to evidence.');
    assert.equal(await page.locator('#resume-link-placeholder').count(), 0);
    assert.equal(await page.locator('a[href="#resume-link-placeholder"]').count(), 1);
    baseline('CV PDF download', 'fail', 2, 'Download link points to an absent fragment.');
    assert.equal(await page.locator('a[href*="linkedin.com"]').count(), 1);
    assert.equal(await page.locator('a[href*="github.com"],a[href*="scholar.google"]').count(), 0);
    baseline('GitHub, LinkedIn, and Google Scholar', 'partial', 1, 'LinkedIn is linked. GitHub and Scholar are absent.');
    await page.locator('header a[href="#contact"]').first().click();
    await visible(page.locator('#contact a[href^="mailto:"]'));
    baseline('Professional contact', 'pass', 1, 'Footer contact and mailto are present.');
    await open(phone);
    await phone.locator('#menu-toggle').click();
    assert.equal(await phone.locator('#mobile-menu a:visible').count(), 5);
    baseline('Mobile navigation', 'pass', 2, 'Menu toggle exposes five section links at 375 px.');
    await open(page, '/what_is_beales_sacculi.html');
    await page.locator('[data-target="definitions"]').click();
    assert.equal(await page.locator('#definitions').evaluate(element => element.classList.contains('active')), true);
    baseline('Interactive research resources', 'pass', 2, 'The peribiliary review loads and the section switch works. Secondary legacy faults are captured separately.');
    await open(page);
    assert.equal(await page.getByText('Pediatric Emergency Medicine', {exact:false}).count(), 0);
    baseline('Pediatric clinical research experience', 'fail', null, 'No PEMRaP or pediatric emergency medicine entry.');
  } else {
    await check('Professional identity', 0, async () => {
      await open(page);
      await visible(heading(page, 'Steven Di Jorio'));
      await visible(page.getByText('B.S. in Biomedical Engineering · Expected May 2027', {exact:true}));
      const hero = await heading(page, 'Steven Di Jorio').boundingBox();
      assert.ok(hero && hero.y + hero.height < 900);
      return 'Name and role are visible in the initial desktop viewport.';
    });
    await check('Featured research accomplishment', 1, async () => {
      await open(page);
      await link(page, 'Optical imaging for liver transplantation').click();
      await visible(heading(page, 'Optical imaging for liver transplantation'));
      assert.equal(new URL(page.url()).hash, '#bile-duct-oct');
      await visible(page.locator('#bile-duct-oct-results').getByText('20 donor bile ducts imaged ex vivo', {exact:false}).first());
      return 'Homepage feature lands at the case with the documented cohort and workflow.';
    });
    await check('Published and under-review papers', 1, async () => {
      await open(page);
      await link(page, 'View citation').click();
      assert.equal(new URL(page.url()).hash, '#neuromorphic-hardware');
      assert.equal(await link(page, 'Read IEEE paper').getAttribute('href'), 'https://doi.org/10.1109/AIxDKE67294.2026.00035');
      assert.equal(await page.locator('#neuromorphic-hardware .authors strong').textContent(), 'Steven Di Jorio');
      await visible(page.locator('#neuromorphic-hardware .citation-doi'));
      assert.equal(await page.locator('#neuromorphic-hardware a').count(), 1);
      const manuscript = page.locator('#spoken-action-under-review');
      await visible(manuscript);
      assert.match(await manuscript.locator('.citation-venue').innerText(), /IEEE AIxDKE 2027.*under review/i);
      assert.match(await manuscript.locator('.authors').innerText(), /^Steven Di Jorio, Abiel M\. Berhanu, Sarah Sharif, Yaser Banad$/);
      assert.equal(await manuscript.locator('.citation-doi').count(), 0);
      const scholarly = JSON.parse(await page.locator('script[type="application/ld+json"]').textContent());
      assert.ok(!scholarly['@graph'].some(record => record['@id'].endsWith('#spoken-action-under-review')));
      return 'The published paper has its DOI, and the newer manuscript has a separate under-review entry and ordered byline.';
    });
    await check('Individual research contribution', 1, async () => {
      await open(page);
      await link(page, 'Optical imaging for liver transplantation').click();
      await visible(heading(page.locator('#bile-duct-oct'), 'My contribution'));
      await visible(page.getByText('I processed 2,000 donor bile duct OCT scans', {exact:false}));
      await link(page, 'OCT workflow and findings').click();
      assert.equal(new URL(page.url()).hash, '#bile-duct-oct-results');
      await visible(page.locator('#bile-duct-oct-results .workflow-figure'));
      assert.match(await page.locator('#bile-duct-oct-results a').first().getAttribute('href'), /#page=135$/);
      return 'An explicit contribution section describes processing, annotation, metadata, and boundary review.';
    });
    await check('Engineering project', 1, async () => {
      await open(page);
      await link(page, 'Wearable stretch-sensor prototype').click();
      assert.equal(new URL(page.url()).hash, '#wearable-sensor');
      await visible(page.getByText('I built the team’s Wheatstone bridge', {exact:false}));
      const wearable = page.locator('#wearable-sensor');
      const benchPhotos = wearable.locator('#wearable-sensor-bench img');
      assert.equal(await benchPhotos.count(), 2);
      for (const photo of await benchPhotos.all()) {
        await photo.scrollIntoViewIfNeeded();
        assert.ok(await photo.evaluate(async img => {await img.decode(); return img.naturalWidth;}));
      }
      assert.ok(await wearable.locator('img[src$="bridge-prototype.webp"]').evaluate(async img => {
        await img.decode();
        return img.naturalWidth;
      }));
      const readings = page.locator('#wearable-sensor-results table');
      assert.match(await readings.innerText(), /460 Ω/);
      assert.match(await readings.innerText(), /0 ADC counts/);
      const screening = page.locator('#adaptive-toothbrush-results table');
      assert.match(await screening.innerText(), /Glove and sleeve\s+4\.06/);
      assert.match(await screening.innerText(), /Head support \(selected\)\s+3\.97/);
      assert.match(await screening.innerText(), /Wrist strap\s+3\.08/);
      const holder = page.locator('#adaptive-toothbrush');
      assert.match(await holder.locator('.case-summary').innerText(), /SolidWorks.*3D-printed/);
      assert.match(await holder.locator('.case-main').innerText(), /3MF build plates.*clamp cycling/s);
      await link(page, 'Prototype demo and SolidWorks').click();
      assert.equal(new URL(page.url()).hash, '#adaptive-toothbrush-fabrication');
      const fabrication = page.locator('#adaptive-toothbrush-fabrication img');
      assert.equal(await fabrication.count(), 3);
      assert.equal(await fabrication.first().getAttribute('src'), '/assets/toothbrush-prototype-demo.webp');
      for (const preview of await fabrication.all()) {
        await preview.scrollIntoViewIfNeeded();
        assert.ok(await preview.evaluate(async img => {await img.decode(); return img.naturalWidth;}));
      }
      const diagram = page.locator('#adaptive-toothbrush-results img');
      await diagram.scrollIntoViewIfNeeded();
      assert.ok(await diagram.evaluate(async img => {await img.decode(); return img.naturalWidth;}));
      return 'The engineering cases show the wearable readings and the capstone’s prototype demonstration, SolidWorks assembly, print preparation, and fit revision.';
    });
    await check('Demonstrated competencies', 2, async () => {
      await open(page);
      await link(page, 'Experience').click();
      await link(page, 'Technical competencies').click();
      await visible(heading(page, 'Technical competencies'));
      await visible(link(page, 'Analog hardware case study'));
      return 'Competencies are grouped and linked to their evidence.';
    });
    await check('Engineering teaching across three courses', 1, async () => {
      await open(page);
      await link(page, 'Teaching experience').click();
      assert.equal(new URL(page.url()).hash, '#ta');
      const experience = await page.locator('#ta .role-details').innerText();
      assert.match(experience, /ENGR 1413.*58 students/);
      assert.match(experience, /ENGR 1421.*test plans/);
      assert.match(experience, /ENGR 2002.*40-student section/);
      await open(page, '/cv/#clinical-research-and-service');
      const teaching = page.getByRole('heading', {name:'Undergraduate Teaching Assistant', exact:true}).locator('..');
      assert.equal(await teaching.locator('.role-details').innerText(), experience);
      return 'The homepage opens the TA entry and the same course-specific evidence is shown in the CV summary.';
    });
    await check('Document views and optional downloads', 2, async () => {
      await open(page);
      await link(page, 'Research CV').click();
      await visible(heading(page, 'Research experience'));
      const section = page.getByRole('navigation', {name: 'CV sections'}).getByRole('link', {name: 'Selected scholarly work'});
      await section.focus();
      await page.keyboard.press('Enter');
      assert.equal(new URL(page.url()).hash, '#scholarly-work');
      for (const [viewLabel, route, title, downloadLabel, filename] of [
        ['View Research CV', '/cv/full/', 'Full Research CV', 'Download Research CV (PDF)', 'steven-di-jorio-cv.pdf'],
        ['View engineering résumé', '/cv/resume/', 'Engineering Résumé', 'Download engineering résumé (PDF)', 'steven-di-jorio-engineering-resume.pdf'],
      ]) {
        await viewDocument(page, link(page, viewLabel), route, title);
        assert.match(await page.locator('.document-body').innerText(), /expected May 2027/i);
        await open(page, '/cv/');
        const [download] = await Promise.all([
          page.waitForEvent('download', {timeout: 8000}), link(page, downloadLabel).click(),
        ]);
        const bytes = await readFile(await download.path());
        assert.equal(download.suggestedFilename(), filename);
        assert.equal(bytes.subarray(0, 5).toString(), '%PDF-');
      }
      return 'Both complete documents can be read on the site or explicitly downloaded as PDFs.';
    });
    await check('GitHub, LinkedIn, and Google Scholar', 0, async () => {
      await open(page);
      for (const [name, expected] of [
        ['GitHub','https://github.com/StevenDijorio'],
        ['LinkedIn','https://www.linkedin.com/in/steven-di-jorio-7634082b1/'],
        ['Google Scholar','https://scholar.google.com/citations?user=Hxj1rXIAAAAJ&hl=en'],
      ]) {
        await visible(link(page, name));
        assert.equal(await link(page, name).getAttribute('href'), expected);
        const box = await link(page, name).boundingBox();
        assert.ok(box && box.y + box.height < 900);
      }
      return 'Three visible hero links match the verified author profiles. External availability is recorded separately.';
    });
    await check('Professional contact', 1, async () => {
      await open(page, '/engineering/');
      await link(page, 'Contact').click();
      assert.equal(page.url(), origin + '/engineering/#contact');
      const footer = page.locator('#contact');
      const email = footer.getByRole('link', {name: recruitingEmail, exact: true});
      await visible(email);
      assert.equal(await email.getAttribute('href'), 'mailto:' + recruitingEmail);
      await page.keyboard.press('Tab');
      assert.equal(await email.evaluate(el => el === document.activeElement), true);
      assert.match(await link(footer, 'Connect on LinkedIn').getAttribute('href'), /^https:\/\/www\.linkedin\.com\/in\//);
      return 'Contact stays on the case page and places the approved email first in the footer’s focus order.';
    });
    await check('Recruiter actions and engineering résumé', 1, async () => {
      for (const [target, height] of [[page, 900], [phone, 812]]) {
        await open(target);
        const masthead = target.locator('.hero');
        for (const label of ['See engineering projects', 'Engineering résumé', 'Analog board and bench tests']) {
          const box = await link(masthead, label).boundingBox();
          assert.ok(box && box.y >= 0 && box.y + box.height < height, label);
        }
      }
      await viewDocument(page, link(page.locator('.hero'), 'Engineering résumé'), '/cv/resume/', 'Engineering Résumé');
      await open(page);
      await link(page, 'See engineering projects').click();
      assert.equal(page.url(), origin + '/engineering/');
      await open(page);
      await link(page, 'Analog board and bench tests').click();
      assert.equal(page.url(), origin + '/engineering/#fugaz');
      return 'Homepage provides the engineering index, direct board case and one-click résumé.';
    });
    await check('Quantization and study evidence', 1, async () => {
      await open(page);
      await link(page, 'Model quantization for portable imaging').click();
      await link(page.locator('#edge-imaging'), 'Benchmark results').click();
      assert.equal(new URL(page.url()).hash, '#edge-imaging-results');
      const table = page.locator('#edge-imaging').getByRole('table');
      const rows = await table.locator('tbody tr').allTextContents();
      assert.deepEqual(rows, ['Float3295.25%385.12.843', 'Quantized95.32%106.53.563']);
      const code = link(page.locator('#edge-inference'), 'Study code, predictions and result tables');
      assert.equal(await code.getAttribute('href'), 'https://github.com/AbielBerhanu/When-Does-a-Spiking-Decision-Core-Help');
      const reproduction = link(page.locator('#edge-inference'), 'Spoken-action reproduction instructions');
      assert.match(await reproduction.getAttribute('href'), /\/paper1_action\/reproduce\.md$/);
      const posterPath = '/assets/pdfs/di-jorio-quantization-poster.pdf';
      const posterLabel = 'View the UReCA quantization poster (PDF)';
      assert.equal(await link(page.locator('#edge-imaging'), posterLabel).getAttribute('href'), posterPath);
      await open(page, '/publications/#quantization-poster');
      assert.equal(await link(page.locator('#quantization-poster'), posterLabel).getAttribute('href'), posterPath);
      const poster = await page.request.get(origin + posterPath, {timeout: 8000});
      assert.equal(poster.status(), 200);
      assert.match(poster.headers()['content-type'], /^application\/pdf/);
      assert.equal((await poster.body()).subarray(0, 5).toString(), '%PDF-');
      return 'Benchmark values, the poster, the study repository, and direct reproduction instructions are available.';
    });
    await check('Mobile navigation and keyboard focus', 2, async () => {
      for (const [label, path] of [['Research','/research/'],['Publications','/publications/'],
        ['Engineering','/engineering/'],['Experience','/experience/'],['Contact','/engineering/#contact']]) {
        await open(phone, '/engineering/');
        await phone.locator('.mobile-menu summary').click();
        assert.equal(await phone.locator('.mobile-menu').evaluate(element => element.open), true);
        await link(phone.locator('.mobile-menu'), label).click();
        assert.equal(phone.url().slice(origin.length), path);
      }
      await open(phone, '/engineering/');
      await phone.locator('.mobile-menu summary').click();
      await viewDocument(phone, link(phone.locator('.mobile-menu'), 'Résumé'), '/cv/resume/', 'Engineering Résumé');
      await open(phone);
      await phone.keyboard.press('Tab');
      const focus = await phone.evaluate(() => ({target:document.activeElement.textContent.trim(),
        outline:getComputedStyle(document.activeElement).outlineWidth}));
      assert.deepEqual(focus, {target:'Skip to content', outline:'3px'});
      await phone.keyboard.press('Enter');
      assert.equal(await phone.evaluate(() => document.activeElement.id), 'main');
      return 'All six mobile menu destinations work. Keyboard focus and Skip to content were observed.';
    });
    await check('Interactive research resources', 3, async () => {
      await open(page);
      await link(page, 'Optical imaging for liver transplantation').click();
      await link(page, 'Interactive peribiliary gland review').click();
      await page.locator('#definitions summary').focus();
      await page.keyboard.press('Space');
      assert.equal(await page.locator('#definitions').evaluate(element => element.open), true);
      await visible(link(page, 'Bosselmann et al. · Histopathology study (2020)'));
      await link(page, 'Explore the transplant injury overview').click();
      await link(page, 'Cytomegalovirus and biliary complications').click();
      await visible(heading(page, 'Cytomegalovirus and biliary complications'));
      for (const alias of ['/cystic_dilation_review', '/cystic_dilation_review/']) {
        await page.goto(origin + alias);
        await page.waitForURL(origin + '/what_is_beales_sacculi.html');
      }
      return 'Keyboard disclosure, overview, restored CMV page, and both historic alias forms work.';
    });
    await check('Pediatric clinical research experience', 1, async () => {
      await open(page);
      await link(page, 'Clinical research experience').click();
      assert.equal(new URL(page.url()).hash, '#pemrap');
      await visible(heading(page, 'Student Research Associate'));
      await visible(page.getByText('entered recruitment and study data in REDCap', {exact:false}));
      return 'PEMRaP duties and clinical program link are available at a direct anchor.';
    });
  }
} finally {
  await browser.close();
  await mkdir(dirname(output), {recursive:true});
  await writeFile(output, JSON.stringify({stage, origin, journeys}, null, 2));
}
console.log(journeys.map(result => `${result.status.toUpperCase()} ${result.name}`).join('\n'));
if (stage !== 'before' && journeys.some(result => result.status !== 'pass')) process.exitCode = 1;
