export const DEFAULT_PERCENT = 45
export const RENUDGE_STEP = 10

export const nudgeText = (percent: number) =>
  `Context is at ${percent}%. Hand this session over now: load the handover skill and follow it with the arguments --auto.`

export function thresholdFrom(setting: string | undefined): number | null {
  const value = setting?.trim()
  if (value === 'off') return null
  const configured = Number(value)
  return configured > 0 ? configured : DEFAULT_PERCENT
}

export function isDue(percent: number, threshold: number, previous: number | null): boolean {
  const due = previous === null ? threshold : previous + RENUDGE_STEP
  return percent >= due
}

interface StepTokens {
  input?: number
  cache?: { read?: number }
}

export function contextTokens(tokens: StepTokens | undefined): number {
  return (tokens?.input ?? 0) + (tokens?.cache?.read ?? 0)
}

const storageKey = (sessionID: string) => `work.nudge.${sessionID}`

export async function setup(ctx: any) {
  const lastStep = new Map<string, number>()
  const controller = new AbortController()

  const contextLimit = async (providerID: string, modelID: string): Promise<number | null> => {
    const models = await ctx.model.list()
    const model = (models?.data ?? []).find((m: any) => m.providerID === providerID && (m.modelID ?? m.id) === modelID)
    const limit = model?.limit?.context
    return typeof limit === 'number' && limit > 0 ? limit : null
  }

  const onTurnEnd = async (sessionID: string) => {
    const threshold = thresholdFrom(process.env.HANDOVER_PERCENT)
    if (threshold === null) return
    const tokens = lastStep.get(sessionID)
    if (!tokens) return
    const session = await ctx.session.get({ sessionID })
    if (!session || session.parentID) return
    const limit = await contextLimit(session.model?.providerID, session.model?.id)
    if (limit === null) return
    const percent = (tokens / limit) * 100
    const stored = await ctx.storage.get(storageKey(sessionID))
    const previous = typeof stored === 'number' ? stored : null
    if (!isDue(percent, threshold, previous)) return
    await ctx.storage.set(storageKey(sessionID), percent)
    ctx.session
      .prompt({ sessionID, text: nudgeText(Math.round(percent)) })
      .catch(() => (previous === null ? ctx.storage.remove(storageKey(sessionID)) : ctx.storage.set(storageKey(sessionID), previous)))
  }

  void (async () => {
    const types = ['session.step.ended', 'session.execution.succeeded']
    for await (const event of ctx.event.subscribe({ types, signal: controller.signal })) {
      const sessionID = event?.data?.sessionID
      if (!sessionID) continue
      if (event.type === 'session.step.ended') {
        lastStep.set(sessionID, contextTokens(event.data.tokens))
      } else {
        await onTurnEnd(sessionID).catch(() => {})
      }
    }
  })().catch(() => {})

  return () => controller.abort()
}
