import { fileURLToPath, pathToFileURL } from 'node:url'
import { dirname } from 'node:path'
import { commandPrompt, loadCatalog, withPath } from './loader.ts'
import { setup as omitInstructions } from './omit-instructions.ts'

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))

export default {
  id: 'agent-marketplace',
  async setup(ctx: any) {
    const catalog = loadCatalog(ROOT)

    await ctx.skill.transform((editor: any) => {
      for (const skill of catalog.skills) editor.add(skill)
    })

    await ctx.agent.transform((editor: any) => {
      for (const def of catalog.agents) {
        editor.update(def.id, (agent: any) => {
          agent.name = def.id
          agent.description = def.description
          agent.mode = 'subagent'
          agent.system = def.system
          agent.permissions = def.permissions
        })
      }
    })

    await ctx.command.transform((editor: any) => {
      for (const command of catalog.commands) {
        editor.add({
          name: command.name,
          description: command.description,
          async execute(input: { sessionID: string; prompt?: string }) {
            await ctx.session.prompt({ sessionID: input.sessionID, text: commandPrompt(command.skill, input.prompt ?? '') })
          },
        })
      }
    })

    if (catalog.bins.length > 0) {
      await ctx.shell.hook('create.before', (event: { env: Record<string, string | undefined> }) => {
        event.env.PATH = withPath(event.env.PATH ?? process.env.PATH, catalog.bins)
      })
    }

    await omitInstructions(ctx)

    const cleanups: Array<() => void> = []
    for (const file of catalog.servers) {
      const mod = await import(pathToFileURL(file).href)
      const cleanup = await mod.setup(ctx)
      if (typeof cleanup === 'function') cleanups.push(cleanup)
    }
    return () => cleanups.forEach(cleanup => cleanup())
  },
}
