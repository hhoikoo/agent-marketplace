import { test } from 'node:test'
import assert from 'node:assert/strict'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { adaptBody, commandPrompt, loadCatalog, parseFrontmatter, toolPermissions, withPath } from '../loader.ts'
import plugin from '../server.ts'

const ROOT = dirname(dirname(dirname(fileURLToPath(import.meta.url))))

test('parseFrontmatter reads scalars, quoted values and lists', () => {
  const { data, body } = parseFrontmatter('---\nname: x\nargument-hint: "<a> [b]"\ntools:\n  - Read\n  - Bash\nempty:\n---\n\nBody\n')
  assert.equal(data.name, 'x')
  assert.equal(data['argument-hint'], '<a> [b]')
  assert.deepEqual(data.tools, ['Read', 'Bash'])
  assert.deepEqual(data.empty, [])
  assert.equal(body, '\nBody\n')
})

test('parseFrontmatter leaves text without frontmatter alone', () => {
  assert.deepEqual(parseFrontmatter('# Title\n'), { data: {}, body: '# Title\n' })
})

test('adaptBody expands the skill folder, strips plugin prefixes and names the arguments', () => {
  const out = adaptBody('Run `${CLAUDE_SKILL_DIR}/x.sh`, then /work:spawn and writing:slop-check on `$ARGUMENTS`; network:foo stays.', '/s')
  assert.equal(out.includes('/s/x.sh'), true)
  assert.equal(out.includes('/spawn'), true)
  assert.equal(out.includes('/work:'), false)
  assert.equal(out.includes('writing:'), false)
  assert.equal(out.includes(' slop-check'), true)
  assert.equal(out.includes('$ARGUMENTS'), false)
  assert.equal(out.includes('network:foo'), true)
})

test('toolPermissions denies everything, then allows the listed tools', () => {
  assert.deepEqual(toolPermissions(['Read', 'Bash', 'Edit', 'Write']), [
    { action: '*', resource: '*', effect: 'deny' },
    { action: 'read', resource: '*', effect: 'allow' },
    { action: 'shell', resource: '*', effect: 'allow' },
    { action: 'edit', resource: '*', effect: 'allow' },
  ])
  assert.deepEqual(toolPermissions([]), [{ action: '*', resource: '*', effect: 'deny' }])
  assert.deepEqual(toolPermissions(undefined), [])
})

test('the catalog holds every plugin skill except the excluded ones', () => {
  const catalog = loadCatalog(ROOT)
  const ids = catalog.skills.map(s => s.id).sort()
  assert.deepEqual(ids, ['diagram', 'grill', 'handover', 'motion', 'pr', 'prose-rules', 'slop-check', 'spawn'])
  for (const skill of catalog.skills) {
    assert.equal(skill.content.includes('${CLAUDE_SKILL_DIR}'), false, skill.id)
    assert.equal(skill.content.includes('$ARGUMENTS'), false, skill.id)
    assert.match(skill.description, /\S/, skill.id)
    assert.equal(skill.path, join(ROOT, 'plugins', skill.path.split('/plugins/')[1]))
  }
})

test('the catalog maps the graders to read-only subagents', () => {
  const catalog = loadCatalog(ROOT)
  assert.deepEqual(catalog.agents.map(a => a.id).sort(), ['diagram-grader', 'slop-grader'])
  for (const agent of catalog.agents) {
    assert.deepEqual(agent.permissions[0], { action: '*', resource: '*', effect: 'deny' })
    assert.equal(agent.permissions.some(p => p.action === 'edit'), false)
    assert.equal(/\b(?:work|writing|diagram):/.test(agent.system), false)
  }
})

test('the catalog adds a command per listed skill, the bin folders and the work server', () => {
  const catalog = loadCatalog(ROOT)
  assert.deepEqual(catalog.commands.map(c => c.name).sort(), ['diagram', 'grill', 'handover', 'motion', 'pr', 'spawn'])
  assert.deepEqual(catalog.bins.map(b => b.slice(ROOT.length)), ['/plugins/diagram/bin', '/plugins/work/bin', '/plugins/writing/bin'])
  assert.deepEqual(catalog.servers.map(s => s.slice(ROOT.length)), ['/plugins/work/opencode/nudge.ts'])
})

test('commandPrompt and withPath', () => {
  assert.equal(commandPrompt('pr', ' 12 docs '), 'Load the pr skill and follow it. Arguments: 12 docs')
  assert.equal(commandPrompt('grill', ''), 'Load the grill skill and follow it.')
  assert.equal(withPath('/a:/b', ['/b', '/c']), '/c:/a:/b')
  assert.equal(withPath(undefined, ['/c']), '/c')
})

test('setup registers skills, agents, commands and the shell hook', async () => {
  const skills: any[] = []
  const agents: Record<string, any> = {}
  const commands: any[] = []
  const hooks: Record<string, Function> = {}
  const prompts: any[] = []
  const ctx = {
    skill: { transform: async (fn: Function) => fn({ add: (s: any) => skills.push(s) }) },
    agent: { transform: async (fn: Function) => fn({ update: (id: string, edit: Function) => edit((agents[id] = {})) }) },
    command: { transform: async (fn: Function) => fn({ add: (c: any) => commands.push(c) }) },
    shell: { hook: async (name: string, fn: Function) => (hooks[name] = fn) },
    session: { prompt: async (input: any) => prompts.push(input) },
    event: { subscribe: async function* () {} },
  }
  const cleanup = await plugin.setup(ctx)
  assert.equal(skills.length, 8)
  assert.equal(agents['slop-grader'].mode, 'subagent')
  assert.equal(typeof agents['slop-grader'].system, 'string')
  const pr = commands.find(c => c.name === 'pr')
  await pr.execute({ sessionID: 's1', prompt: '12' })
  assert.deepEqual(prompts, [{ sessionID: 's1', text: 'Load the pr skill and follow it. Arguments: 12' }])
  const event = { env: { PATH: '/usr/bin' } as Record<string, string | undefined> }
  hooks['create.before'](event)
  assert.match(event.env.PATH ?? '', /plugins\/work\/bin:.*\/usr\/bin$/)
  assert.equal(typeof cleanup, 'function')
  cleanup()
})
