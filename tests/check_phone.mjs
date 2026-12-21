// Load the phone's actual TypeScript readers, without the React Native UI.
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';

const [, , checkout, pem, nbt, expected, version, sequence] = process.argv;
const protocol = pathToFileURL(checkout + '/src/protocol/').href;
registerHooks({
  resolve(specifier, ctx, next) {
    if (ctx.parentURL?.startsWith(protocol) && /^\.\/\w+$/.test(specifier)) specifier += '.ts';
    return next(specifier, ctx);
  },
});
const { readDeveloperKey } = await import(protocol + 'developerKey.ts');
const { parsePackageHead, HEAD_READ } = await import(protocol + 'packageHeader.ts');
const { PERM } = await import(protocol + 'permissions.ts');
const key = readDeveloperKey(readFileSync(pem, 'utf8'));
const bytes = readFileSync(nbt);
const info = parsePackageHead(bytes.subarray(0, HEAD_READ), bytes.length);
assert.equal(key.fingerprint, expected);
assert.equal(info.app, 'sport-hud');
assert.equal(info.packageFormat, 2);
assert.equal(info.permissions, PERM.carData);
assert.equal(info.version, version);
assert.equal(info.sequence, sequence);
assert.deepEqual(info.settings.map(s => s.key), ['layout', 'accent', 'brightness', 'maximum', 'red', 'resume', 'mode']);
assert.deepEqual(info.settings[6].choices, ['display', 'self-test']);
assert.equal(info.settings[6].value, 'display');
assert.deepEqual(info.settings[0].choices, ['classic', 'g-meter', 'output', 'warm-up', 'shift', 'm-view']);
assert.equal(info.settings[0].value, 'classic');
console.log('Phone import passed', key.fingerprint, info.app, info.version, info.settings.length, 'settings');
