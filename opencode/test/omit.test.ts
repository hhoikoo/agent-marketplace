import { test } from 'node:test'
import assert from 'node:assert/strict'
import { dropInstructions, setup } from '../omit-instructions.ts'

const part = (instructions: Array<[string, string]>) => ({
  type: 'text',
  text: instructions.map(([, text]) => text).join('\n\n'),
  metadata: { experimental: { instructions: instructions.map(([key, text]) => ({ key, text })) } },
})

test('dropInstructions removes the instructions entry and keeps the date and environment', () => {
  const system = [{ type: 'text', text: 'agent prompt' }, part([['core/instructions', 'RULES'], ['core/date', 'DATE'], ['core/environment', 'ENV']])]
  const out = dropInstructions(system)
  assert.equal(out.length, 2)
  assert.equal(out[0].text, 'agent prompt')
  assert.equal(out[1].text, 'DATE\n\nENV')
  assert.deepEqual(out[1].metadata?.experimental?.instructions?.map(i => i.key), ['core/date', 'core/environment'])
})

test('dropInstructions drops a part that held only the instructions and leaves other parts alone', () => {
  const other = part([['core/codemode', 'CODE']])
  assert.deepEqual(dropInstructions([part([['core/instructions', 'RULES']]), other]), [other])
})

test('setup edits the system prompt in place for the listed agents only', async () => {
  let hook: Function = () => {}
  await setup({ options: { omitInstructions: ['cold-reader'] }, session: { hook: async (_: string, fn: Function) => (hook = fn) } })
  const cold = { agent: 'cold-reader', system: [part([['core/instructions', 'RULES'], ['core/date', 'DATE']])] }
  const build = { agent: 'build', system: [part([['core/instructions', 'RULES'], ['core/date', 'DATE']])] }
  const coldSystem = cold.system
  hook(cold)
  hook(build)
  assert.equal(cold.system, coldSystem)
  assert.equal(cold.system[0].text, 'DATE')
  assert.equal(build.system[0].text, 'RULES\n\nDATE')
})

test('setup adds no hook without the option', async () => {
  let hooked = false
  await setup({ options: {}, session: { hook: async () => (hooked = true) } })
  assert.equal(hooked, false)
})
