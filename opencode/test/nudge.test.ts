import { test } from 'node:test'
import assert from 'node:assert/strict'
import { contextTokens, isDue, nudgeText, setup, thresholdFrom } from '../../plugins/work/opencode/nudge.ts'

test('thresholdFrom reads HANDOVER_PERCENT', () => {
  assert.equal(thresholdFrom(undefined), 45)
  assert.equal(thresholdFrom('60'), 60)
  assert.equal(thresholdFrom('junk'), 45)
  assert.equal(thresholdFrom(' off '), null)
})

test('isDue nudges at the threshold, then every 10 points', () => {
  assert.equal(isDue(44, 45, null), false)
  assert.equal(isDue(45, 45, null), true)
  assert.equal(isDue(54, 45, 45), false)
  assert.equal(isDue(55, 45, 45), true)
})

test('contextTokens adds cache reads to the input', () => {
  assert.equal(contextTokens({ input: 100, cache: { read: 50 } }), 150)
  assert.equal(contextTokens(undefined), 0)
})

function fakeCtx(events: any[], sessions: Record<string, any>) {
  const store = new Map<string, unknown>()
  const prompts: any[] = []
  const ctx = {
    event: {
      subscribe: async function* () {
        for (const event of events) yield event
      },
    },
    session: {
      get: async ({ sessionID }: { sessionID: string }) => sessions[sessionID],
      prompt: async (input: any) => {
        prompts.push(input)
      },
    },
    model: { list: async () => ({ data: [{ providerID: 'p', modelID: 'm', limit: { context: 1000 } }] }) },
    storage: {
      get: async (key: string) => store.get(key),
      set: async (key: string, value: unknown) => void store.set(key, value),
      remove: async (key: string) => void store.delete(key),
    },
  }
  return { ctx, prompts }
}

const step = (sessionID: string, input: number) => ({ type: 'session.step.ended', data: { sessionID, tokens: { input } } })
const turnEnd = (sessionID: string) => ({ type: 'session.execution.succeeded', data: { sessionID } })
const settle = () => new Promise(resolve => setTimeout(resolve, 20))

test('the main session gets one nudge past the threshold and another 10 points later', async () => {
  delete process.env.HANDOVER_PERCENT
  const { ctx, prompts } = fakeCtx(
    [step('s', 400), turnEnd('s'), step('s', 500), turnEnd('s'), step('s', 540), turnEnd('s'), step('s', 600), turnEnd('s')],
    { s: { id: 's', model: { providerID: 'p', id: 'm' } } },
  )
  await setup(ctx)
  await settle()
  assert.deepEqual(prompts, [
    { sessionID: 's', text: nudgeText(50) },
    { sessionID: 's', text: nudgeText(60) },
  ])
})

test('child sessions and HANDOVER_PERCENT=off get no nudge', async () => {
  const sessions = { c: { id: 'c', parentID: 's', model: { providerID: 'p', id: 'm' } } }
  const child = fakeCtx([step('c', 900), turnEnd('c')], sessions)
  await setup(child.ctx)
  await settle()
  assert.deepEqual(child.prompts, [])

  process.env.HANDOVER_PERCENT = 'off'
  const off = fakeCtx([step('s', 900), turnEnd('s')], { s: { id: 's', model: { providerID: 'p', id: 'm' } } })
  await setup(off.ctx)
  await settle()
  delete process.env.HANDOVER_PERCENT
  assert.deepEqual(off.prompts, [])
})
