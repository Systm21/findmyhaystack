/*
 * Development only: a fake Python API, so the UI can be designed in a normal browser.
 * Active only when the page is opened with ?mock (never inside the app window).
 */
(() => {
  if (!location.search.includes('mock') || window.pywebview) return;
  const emit = (e) => setTimeout(() => window.fmhEvent && window.fmhEvent(e), 0);
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const rnd = (n) => btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(n))));
  const hex = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((b) => b.toString(16).padStart(2, '0')).join('');
  const defaultPower = (both, battery = 'CR2032') => ({ googleInterval: both ? 1000 : 2000, appleInterval: both ? 1000 : 5000, networkInterval: 10, battery });
  const state = {
    version: '0.2.0',
    platform: 'win32',
    hardware: { nrf51: 'nRF51 (iBeacon)', nrf52810: 'nRF52810', nrf52: 'nRF52832', esp32: 'ESP32' },
    firmware: { nrf51: true, nrf52810: true, nrf52: true, esp32: true, openocd: true },
    batteries: { CR2032: 225, CR2450: 620, CR2477: 1000, '2xAAA': 1000, '2xAA': 2500 },
    googleIntervals: [100, 200, 500, 1000, 2000],
    appleIntervals: [500, 1000, 2000, 5000],
    networkIntervals: [10, 20, 30],
    google: { signedIn: location.search.includes('google'), account: 'you@example.com' },
    tags: [],
    dataDir: 'C:\\Users\\you\\AppData\\Roaming\\FindMyHaystack Studio',
  };
  if (location.search.includes('tags')) {
    state.tags.push({
      id: 't1', name: 'Keys', color: '#30D158', icon: 'key.fill', hardware: 'nrf51', created: 1765600000, flashed: 1765610000,
      power: defaultPower(true, 'CR2477'), defaultPower: defaultPower(true), flashedPower: { ...defaultPower(true), googleInterval: 2000 },
      apple: { count: 12, rolling: true, interval: 30, keys: Array.from({ length: 12 }, () => ({ public: rnd(28), hashed: rnd(32) })) },
      google: { id: 'a1b2c3d4-1234-5678-9abc-def012345678', rolling: true, eid: null, pairDate: 1765600000 },
    });
  }
  async function task(type, lines, result, fail) {
    emit({ type, state: 'running' });
    for (const line of lines) { await wait(450); emit({ type, state: 'log', line }); }
    await wait(400);
    emit(fail ? { type, state: 'error', error: fail } : { type, state: 'done', result });
  }
  window.pywebview = {
    api: {
      get_state: async () => JSON.parse(JSON.stringify(state)),
      open_url: async (u) => window.open(u),
      serial_ports: async () => [{ device: 'COM5', description: 'CP210x USB to UART Bridge' }],
      google_login: async () => {
        task('google-login', ['Opening Google Chrome – sign in with your Google account.', '[ChromeDriver] Installed and browser started.', 'Signed in. 3 device(s) in Find Hub.'], null);
        setTimeout(() => { state.google.signedIn = true; }, 1500);
        return { ok: true };
      },
      google_logout: async () => { state.google.signedIn = false; return state.google; },
      google_export_secrets: async () => ({ ok: true, path: 'C:\\Users\\you\\google_secrets.json' }),
      create_tag: async (o) => {
        const tag = {
          id: 't' + Date.now(), name: o.name || 'My tag', color: o.color, icon: o.icon, hardware: o.hardware, created: Date.now() / 1000, flashed: null,
          power: defaultPower(o.apple.enabled && o.google.enabled), defaultPower: defaultPower(o.apple.enabled && o.google.enabled), flashedPower: null,
          apple: o.apple.enabled ? { count: o.apple.rolling ? o.apple.count : 1, rolling: o.apple.rolling, interval: o.apple.rolling ? o.apple.interval : 0, keys: [] } : null,
          google: o.google.enabled ? { id: crypto.randomUUID(), rolling: o.google.rolling, eid: o.google.rolling ? null : hex(20), pairDate: Date.now() / 1000 } : null,
        };
        if (tag.apple) tag.apple.keys = Array.from({ length: tag.apple.count }, () => ({ public: rnd(28), hashed: rnd(32) }));
        task('create-tag', [tag.apple ? `Generating ${tag.apple.count} Apple Find My key(s) …` : null, tag.google ? 'Registering the tag in your Google account …' : null, 'Tag created.'].filter(Boolean), tag);
        setTimeout(() => state.tags.push(tag), 1000);
        return { ok: true };
      },
      set_power: async (id, o) => {
        const t = state.tags.find((x) => x.id === id);
        t.power = { ...t.power, ...o };
        return { ok: true, tag: t };
      },
      edit_tag: async (id, o) => { const t = Object.assign(state.tags.find((x) => x.id === id), o); return { ok: true, tag: t }; },
      delete_tag: async (id) => { state.tags = state.tags.filter((t) => t.id !== id); return { ok: true }; },
      export_app_file: async () => ({ ok: true, path: 'Keys.json' }),
      save_firmware: async () => ({ ok: true, path: 'nrf51_keys.bin' }),
      check_programmer: async () => { task('check', ['Open On-Chip Debugger 0.12.0+dev', 'Info : STLINK V2J37S7 (API v2) VID:PID 0483:3748', 'Info : Target voltage: 3.24', 'Info : nrf51.cpu: hardware has 4 breakpoints, 2 watchpoints'], { ok: true }); return { ok: true }; },
      flash_tag: async (id) => {
        const t = state.tags.find((x) => x.id === id);
        task('flash', ['Apple Find My: 12 key(s) written at offset 129108', 'Google Find Hub: rolling EIDs, clock set to 812 s after pairing', 'Erasing the chip and writing the firmware …', '** Programming Finished **', '** Verified OK **', 'Done – the tag is advertising now.'], t);
        setTimeout(() => { t.flashed = Date.now() / 1000; t.flashedPower = { ...t.power }; }, 2500);
        return { ok: true };
      },
    },
  };
})();
