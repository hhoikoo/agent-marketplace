import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

export type Frontmatter = Record<string, string | string[]>

export interface Manifest {
  exclude?: string[]
  commands?: string[]
  server?: string
}

export interface SkillDef {
  id: string
  name: string
  description: string
  path: string
  content: string
}

export interface Permission {
  action: string
  resource: string
  effect: 'allow' | 'deny' | 'ask'
}

export interface AgentDef {
  id: string
  description: string
  system: string
  permissions: Permission[]
}

export interface CommandDef {
  name: string
  description: string
  skill: string
}

export interface Catalog {
  skills: SkillDef[]
  agents: AgentDef[]
  commands: CommandDef[]
  bins: string[]
  servers: string[]
}

export function parseFrontmatter(text: string): { data: Frontmatter; body: string } {
  const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(text)
  if (!match) return { data: {}, body: text }
  const data: Frontmatter = {}
  let listKey: string | null = null
  for (const line of match[1].split(/\r?\n/)) {
    const item = /^\s+-\s+(.*)$/.exec(line)
    if (item && listKey) {
      const list = data[listKey]
      if (Array.isArray(list)) list.push(unquote(item[1].trim()))
      continue
    }
    const pair = /^([A-Za-z][\w-]*):\s*(.*)$/.exec(line)
    if (!pair) continue
    const [, key, value] = pair
    if (value.trim() === '') {
      data[key] = []
      listKey = key
    } else {
      data[key] = unquote(value.trim())
      listKey = null
    }
  }
  return { data, body: match[2] }
}

function unquote(value: string): string {
  const quoted = /^"(.*)"$/.exec(value) ?? /^'(.*)'$/.exec(value)
  return quoted ? quoted[1].replace(/\\"/g, '"') : value
}

const PLUGIN_PREFIX = /(?<![\w-])(\/?)(?:work|writing|diagram):([a-z][a-z0-9-]*)/g

const ARGUMENTS_TEXT = 'the arguments (the text given after the command, else the user\'s request)'

export function adaptBody(body: string, skillDir: string): string {
  return body
    .replaceAll('${CLAUDE_SKILL_DIR}', skillDir)
    .replace(PLUGIN_PREFIX, '$1$2')
    .replaceAll('`$ARGUMENTS`', ARGUMENTS_TEXT)
    .replaceAll('$ARGUMENTS', ARGUMENTS_TEXT)
}

const TOOL_ACTIONS: Record<string, string[]> = {
  Read: ['read'],
  Grep: ['grep'],
  Glob: ['glob'],
  Bash: ['shell'],
  Edit: ['edit'],
  Write: ['edit'],
  NotebookEdit: ['edit'],
  Skill: ['skill'],
  Agent: ['subagent'],
  Task: ['subagent'],
  WebFetch: ['webfetch'],
  WebSearch: ['websearch'],
}

export function toolPermissions(tools: string[] | undefined): Permission[] {
  if (tools === undefined) return []
  const allowed = new Set<string>()
  for (const tool of tools) for (const action of TOOL_ACTIONS[tool] ?? []) allowed.add(action)
  return [
    { action: '*', resource: '*', effect: 'deny' },
    ...[...allowed].map(action => ({ action, resource: '*', effect: 'allow' as const })),
  ]
}

function asString(value: string | string[] | undefined): string {
  return typeof value === 'string' ? value : ''
}

function asList(value: string | string[] | undefined): string[] | undefined {
  if (value === undefined) return undefined
  return Array.isArray(value) ? value : value.split(/[\s,]+/).filter(Boolean)
}

function readManifest(pluginDir: string): Manifest | null {
  const file = join(pluginDir, '.opencode-plugin', 'plugin.json')
  if (!existsSync(file)) return null
  return JSON.parse(readFileSync(file, 'utf8')) as Manifest
}

function subdirs(dir: string): string[] {
  if (!existsSync(dir)) return []
  return readdirSync(dir, { withFileTypes: true })
    .filter(entry => entry.isDirectory())
    .map(entry => entry.name)
    .sort()
}

export function loadCatalog(root: string): Catalog {
  const catalog: Catalog = { skills: [], agents: [], commands: [], bins: [], servers: [] }
  const pluginsDir = join(root, 'plugins')
  for (const plugin of subdirs(pluginsDir)) {
    const pluginDir = join(pluginsDir, plugin)
    const manifest = readManifest(pluginDir)
    if (!manifest) continue
    const exclude = new Set(manifest.exclude ?? [])

    for (const name of subdirs(join(pluginDir, 'skills'))) {
      if (exclude.has(name)) continue
      const skillDir = join(pluginDir, 'skills', name)
      const path = join(skillDir, 'SKILL.md')
      if (!existsSync(path)) continue
      const { data, body } = parseFrontmatter(readFileSync(path, 'utf8'))
      catalog.skills.push({
        id: asString(data.name) || name,
        name: asString(data.name) || name,
        description: asString(data.description),
        path,
        content: adaptBody(body, skillDir),
      })
    }

    const agentsDir = join(pluginDir, 'agents')
    if (existsSync(agentsDir)) {
      for (const file of readdirSync(agentsDir).filter(f => f.endsWith('.md')).sort()) {
        const { data, body } = parseFrontmatter(readFileSync(join(agentsDir, file), 'utf8'))
        catalog.agents.push({
          id: asString(data.name) || file.replace(/\.md$/, ''),
          description: asString(data.description),
          system: adaptBody(body, agentsDir).trim(),
          permissions: toolPermissions(asList(data.tools)),
        })
      }
    }

    for (const name of manifest.commands ?? []) {
      const skill = catalog.skills.find(s => s.id === name)
      if (!skill) continue
      catalog.commands.push({ name, description: skill.description, skill: name })
    }

    const bin = join(pluginDir, 'bin')
    if (existsSync(bin)) catalog.bins.push(bin)

    if (manifest.server) catalog.servers.push(join(pluginDir, manifest.server))
  }
  return catalog
}

export function commandPrompt(skill: string, args: string): string {
  const rest = args.trim()
  return rest
    ? `Load the ${skill} skill and follow it. Arguments: ${rest}`
    : `Load the ${skill} skill and follow it.`
}

export function withPath(current: string | undefined, bins: string[]): string {
  const parts = (current ?? '').split(':').filter(Boolean)
  return [...bins.filter(b => !parts.includes(b)), ...parts].join(':')
}
