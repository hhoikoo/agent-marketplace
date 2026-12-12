export const INSTRUCTIONS_KEY = 'core/instructions'

interface Instruction {
  key: string
  text: string
}

interface SystemPart {
  type: string
  text: string
  metadata?: { experimental?: { instructions?: Instruction[] } }
}

export function dropInstructions(system: SystemPart[]): SystemPart[] {
  const out: SystemPart[] = []
  for (const part of system) {
    const instructions = part.metadata?.experimental?.instructions
    if (!instructions || !instructions.some(i => i.key === INSTRUCTIONS_KEY)) {
      out.push(part)
      continue
    }
    const kept = instructions.filter(i => i.key !== INSTRUCTIONS_KEY)
    if (kept.length === 0) continue
    out.push({
      ...part,
      text: kept.map(i => i.text).join('\n\n'),
      metadata: { ...part.metadata, experimental: { ...part.metadata?.experimental, instructions: kept } },
    })
  }
  return out
}

export function dropInPlace(system: SystemPart[]): void {
  system.splice(0, system.length, ...dropInstructions(system))
}

export async function setup(ctx: any) {
  const agents = new Set<string>(Array.isArray(ctx.options?.omitInstructions) ? ctx.options.omitInstructions : [])
  if (agents.size === 0) return
  await ctx.session.hook('context', (event: { agent?: string; system: SystemPart[] }) => {
    if (event.agent && agents.has(event.agent)) dropInPlace(event.system)
  })
}
