import {chromium} from '@playwright/test';
import {mkdir, readFile} from 'node:fs/promises';

const base = process.env.DRIVE_SENTINEL_TEST_URL || 'http://127.0.0.1:8000';
const browser = await chromium.launch({executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
const dir = '../.test-tmp/ui-screenshots';
await mkdir(dir, {recursive: true});
for (const viewport of [{width:1366,height:768},{width:1920,height:1080}]) {
  const login = process.env.DRIVE_SENTINEL_TEST_PASSWORD_FILE;
  const httpCredentials = login ? {username:'examiner', password:await readFile(login,'utf8'), origin:base} : undefined;
  const page = await browser.newPage({viewport, httpCredentials});
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto(base, {waitUntil:'networkidle'});
  await page.getByText('Live', {exact:true}).first().waitFor();
  for (const name of ['Overview','Live Monitoring','Candidates','Test Sessions','Evidence & Alerts','Reports','System Health','Settings']) {
    await page.getByRole('button', {name, exact:true}).click();
    if (process.env.DRIVE_SENTINEL_DISPOSABLE === '1') {
      const button = name => page.getByRole('button',{name,exact:true});
      if (name === 'Live Monitoring') {
        await button('Start session').click();
        await page.getByRole('button',{name:/^Brake /}).click();
        await button('Pause').click();
        await button('Resume').click();
        await button('End').click();
        await button('Start session').waitFor();
      }
      if (name === 'Evidence & Alerts') {
        await page.getByRole('combobox').selectOption('pedal');
        await page.getByRole('button',{name:/Pedal pressed/i}).first().click();
      }
      if (name === 'Reports') {
        await page.locator('.report-row').first().click();
        for (const format of ['PDF','JSON']) {
          const download = page.waitForEvent('download');
          await page.getByRole('link',{name:'Download '+format}).click();
          if (await (await download).failure()) throw Error(format+' download failed');
        }
      }
      if (name === 'System Health') {
        await page.getByText('Resolve the required checks below.').waitFor();
      }
    }
    await page.waitForTimeout(150);
    await page.screenshot({path:`${dir}/${viewport.width}-${name.replaceAll(' ','-').replaceAll('&','and')}.png`, fullPage:false});
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    if (overflow) throw new Error(`Horizontal overflow on ${name} at ${viewport.width}px`);
  }
  if (errors.length) throw new Error(errors.join('\n'));
  await page.close();
}
await browser.close();
console.log('Visual inspection screenshots written to .test-tmp/ui-screenshots');
