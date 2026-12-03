import { expect, test } from 'claude-code/testing'

const BAND = {
  plugin: 'slash-menu',
  component: 'AbovePrompt',
  requestId: 'band',
  props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 20, bodyColumns: 150, scroll: { offset: 0, bodyRows: 19 }, view: {} },
} as const

const names = (prefix: string, n: number) => Array.from({ length: n }, (_, i) => `${prefix}-${String(i).padStart(2, '0')}`)
const entries = [
  ...names('chat', 20).map((name, i) => ({ name, description: `about ${name}`, source: 'builtin', group: 'chat', rank: i < 3 ? 1 : 2 })),
  ...names('model', 8).map(name => ({ name, description: `about ${name}`, source: 'builtin', group: 'model', rank: 1 })),
  ...names('code', 6).map(name => ({ name, description: `about ${name}`, source: 'builtin', group: 'code', rank: 2 })),
  { name: 'old-thing', description: '(removed) gone', source: 'builtin', group: 'legacy', rank: 3 },
]

// The menu as stored, so moves and toggles made in a test are read back.
function seed(on: any, menu: object) {
  const store = {
    catalog: { value: { shape: 'catalog-3', value: { entries, isJudging: false, usage: { 'model-07': 3 } } }, version: 1 },
    menu: { value: { shape: 'menu-2', value: { isOpen: true, query: '', selected: null, isFilled: false, expanded: [], ...menu } }, version: 1 },
  } as Record<string, { value: unknown; version: number }>
  on('state.get', (_: unknown, e: { key: string }) => ({ value: store[e.key] }))
  on('state.set', (_: unknown, e: { key: string; value: unknown }) => {
    const at = store[e.key]!
    at.value = e.value
    at.version += 1
    return { value: { isSet: true, version: at.version } }
  })
  on('prompt.fill', () => ({ isFilled: true }))
  return () => (store.menu!.value as { value: { selected: string | null; expanded: string[] } }).value
}

// A band too short for the 20 chat commands: 3 rows of 4 columns.
const SHORT = { ...BAND, props: { ...BAND.props, maxRows: 10 } }

test('the menu fits the band and pins Frequent and the details', async ($, on) => {
  seed(on, {})
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect(await ui.find({ type: 'Text', text: /^Frequent$/ })).toBeDefined()
    expect(await ui.find({ key: 'b:model-07' })).toBeDefined()
    // The details show the first command.
    expect(await ui.find({ type: 'Text', text: /about model-07/ })).toBeDefined()
    // Legacy waits in the footer.
    expect(await ui.find({ key: 'legacy' })).toBeDefined()
    expect(await ui.find({ key: 'b:old-thing' })).toBeUndefined()
    await ui.unmount()
  }
})

test('an opened box shows its commands in columns', async ($, on) => {
  seed(on, { expanded: ['chat'] })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ key: 'b:chat-19' })).toBeDefined()
  expect(await ui.find({ key: 'less:chat' })).toBeDefined()
  await ui.unmount()
})

test('the open legacy box lists what is kept for old habits', async ($, on) => {
  seed(on, { expanded: ['legacy'] })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ key: 'b:old-thing' })).toBeDefined()
  await ui.unmount()
})

test('an opened box has the grid to itself and scrolls the rest', async ($, on) => {
  seed(on, { expanded: ['chat'] })
  const ui = await $.ui.mount({ ...SHORT, surface: 'terminal' })
  expect(await ui.find({ key: 'g:model' })).toBeUndefined()
  expect(await ui.find({ key: 'b:model-07' })).toBeDefined()
  expect(await ui.find({ key: 'b:chat-00' })).toBeDefined()
  expect(await ui.find({ key: 'b:chat-19' })).toBeUndefined()
  expect(await ui.find({ type: 'Button', text: /8 more ▸/ })).toBeDefined()
  expect(await ui.find({ type: 'Button', text: /when searched/ })).toBeUndefined()
  await ui.unmount()
})

test('the open box scrolls to the selected command', async ($, on) => {
  seed(on, { expanded: ['chat'], selected: 'chat-19', isFilled: true })
  const ui = await $.ui.mount({ ...SHORT, surface: 'terminal' })
  expect(await ui.find({ key: 'b:chat-19' })).toBeDefined()
  expect(await ui.find({ key: 'b:chat-00' })).toBeUndefined()
  expect(await ui.find({ type: 'Button', text: /◂ 9 more/ })).toBeDefined()
  await ui.unmount()
})

test('moving down visits every command of the open box in order', async ($, on) => {
  const menu = seed(on, { expanded: ['chat'] })
  const ui = await $.ui.mount({ ...SHORT, surface: 'terminal' })
  const visited: (string | null)[] = []
  for (let i = 0; i < 22; i++) {
    await ui.press({ key: 'down' })
    visited.push(menu().selected)
  }
  expect(visited).toEqual([...names('chat', 20), 'model-07', 'chat-00'])
  await ui.unmount()
})

test('fewer brings the grid back', async ($, on) => {
  const menu = seed(on, { expanded: ['chat'] })
  const ui = await $.ui.mount({ ...SHORT, surface: 'terminal' })
  await ui.press({ key: 'less:chat' })
  expect(menu().expanded).toEqual([])
  await ui.unmount()
  const again = await $.ui.mount({ ...SHORT, surface: 'terminal' })
  expect(await again.find({ key: 'g:model' })).toBeDefined()
  expect(await again.find({ key: 'g:chat' })).toBeDefined()
  await again.unmount()
})
