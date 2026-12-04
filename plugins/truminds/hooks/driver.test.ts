import { expect, test } from 'claude-code/testing'
import { agentEnded, agentStarted, drive, onSessionCommand, plain, refusal, type Deps } from './driver'

function deps(actions: any[], log: string[]): Deps {
  let i = 0
  return {
    tsl: async () => ({ ok: true, data: actions[i++] ?? { action: 'done', say: 'ok' } }),
    tslText: async (args) => (args[0] === 'step' ? '# Step brief\nx' : 'package'),
    spawn: async (t) => {
      log.push('spawn ' + t)
      return 'done'
    },
    say: (t) => log.push('say ' + t),
    handBack: (t, p) => log.push('back ' + t + (p ? ' +prompt' : '')),
  }
}

test('steps run in order and the loop stops on ask', async () => {
  const log: string[] = []
  await drive('r1', deps([
    { action: 'run_step', step: 'a', attempt: 1, artifact_path: 'p', runner: { context: 'full' }, say: 'Step a' },
    { action: 'run_reviewer', step: 'a', attempt: 1, artifact_path: 'p', say: 'Review (1/2) via tsl decide' },
    { action: 'ask', step: 'b', say: 'Questions' },
    { action: 'run_step', step: 'never', attempt: 1, artifact_path: 'p' },
  ], log))
  expect(log).toEqual([
    'say Step a', 'spawn truminds:step-runner',
    'spawn truminds:reviewer',
    'back Questions +prompt',
  ])
})

test('done stops without a prompt, and one step is never started twice', async () => {
  const log: string[] = []
  await drive('r2', deps([{ action: 'done', say: 'All done' }], log))
  expect(log).toEqual(['back All done'])
  const log2: string[] = []
  const s = { action: 'run_step', step: 'a', attempt: 1, artifact_path: 'p' }
  await drive('r3', deps([s, s], log2))
  expect(log2.filter((l) => l.startsWith('spawn'))).toHaveLength(1)
  expect(log2[log2.length - 1]).toContain('did not move on')
})

test('a failed spawn hands back to the session', async () => {
  const log: string[] = []
  const d = deps([{ action: 'run_step', step: 'a', attempt: 1, artifact_path: 'p' }], log)
  d.spawn = async () => {
    throw new Error('no')
  }
  await drive('r4', d)
  expect(log[0]).toContain('back Step a could not run')
})

test('plain text hides tsl internals', async () => {
  expect(plain('Retrying (1/2).\nRun `tsl decide x` now\nE-CHK-01 failed\nStep ok')).toBe('Retrying. Step ok')
})

test('a batch spawns every open step at once', async () => {
  const log: string[] = []
  const calls: string[][] = []
  const batch = (actions: any[]) => ({ action: 'batch', say: 'Two steps', actions })
  const envs = [
    batch([
      { action: 'run_step', step: 'ut', attempt: 1, artifact_path: 'u' },
      { action: 'run_step', step: 'secrev', attempt: 1, artifact_path: 's' },
    ]),
    batch([
      { action: 'run_reviewer', step: 'ut', attempt: 1, artifact_path: 'u' },
      { action: 'run_reviewer', step: 'secrev', attempt: 1, artifact_path: 's' },
    ]),
    batch([{ action: 'done', say: 'All done' }]),
  ]
  let i = 0
  let live = 0
  let most = 0
  const d: Deps = {
    tsl: async (args) => {
      calls.push(args)
      log.push('next live=' + live)
      return { ok: true, data: envs[Math.min(i++, envs.length - 1)] }
    },
    tslText: async (args) => (args[0] === 'step' ? '# Step brief\nx' : 'package'),
    spawn: async (t) => {
      live++
      most = Math.max(most, live)
      await new Promise((r) => setTimeout(r, 5))
      live--
      log.push('spawn ' + t)
      return 'done'
    },
    say: () => undefined,
    handBack: (t) => log.push('back ' + t),
  }
  await drive('r5', d)
  expect(calls[0]).toEqual(['next', 'r5', '--all', '--json'])
  expect(most).toBeGreaterThanOrEqual(2)
  expect(log.filter((l) => l.startsWith('next'))[0]).toBe('next live=0')
  expect(log[log.length - 1]).toBe('back All done')
})

test('a repeated step in a batch hands back', async () => {
  const log: string[] = []
  const b = { action: 'batch', say: '', actions: [{ action: 'run_step', step: 'ut', attempt: 1, artifact_path: 'u' }] }
  await drive('r6', deps([b, b], log))
  expect(log[log.length - 1]).toContain('Step ut did not move on')
})

test('a main-session step is handed back once, never run here', async () => {
  const log: string[] = []
  const plan = { action: 'run_reviewer', step: 'plan', attempt: 1, artifact_path: 'p', say: 'Review of plan' }
  const d = deps([plan, plan], log)
  d.forked = ['impl', 'ut']
  await drive('r7', d)
  await drive('r7', d) // the session ended its turn without acting (a usage limit): no new prompt
  expect(log).toEqual(['back Review of plan +prompt'])
})

test('a failure hands back once per run state', async () => {
  const log: string[] = []
  const d = deps([], log)
  d.tsl = async () => undefined
  d.stamp = 's1'
  await drive('r8', d)
  await drive('r8', d)
  d.stamp = 's2'
  await drive('r8', d)
  expect(log.filter((l) => l.startsWith('back'))).toHaveLength(2)
})

test('a step moves on when its own subagent ends, without waiting for a slower one', async () => {
  const log: string[] = []
  let releaseB: () => void = () => undefined
  const bDone = new Promise<void>((r) => (releaseB = r))
  const a = { action: 'run_step', step: 'a', attempt: 1, artifact_path: 'pa' }
  const b = { action: 'run_step', step: 'b', attempt: 1, artifact_path: 'pb' }
  const revA = { action: 'run_reviewer', step: 'a', attempt: 1, artifact_path: 'pa' }
  const envs = [
    { action: 'batch', say: 'Two', actions: [a, b] },
    { action: 'batch', say: '', actions: [b, revA] },
    { action: 'batch', say: '', actions: [b] },
    { action: 'done', say: 'All done' },
  ]
  let i = 0
  const d: Deps = {
    tsl: async () => ({ ok: true, data: envs[i++] }),
    tslText: async (args) => (args[0] === 'step' ? '# Step brief\n' + args[2] : 'package ' + args[2]),
    spawn: async (t, p) => {
      const who = t.includes('reviewer') ? 'reviewer-a' : p.includes('pb') ? 'b' : 'a'
      log.push('start ' + who)
      if (who === 'b') {
        await bDone
        log.push('end b')
      }
      return 'done'
    },
    say: () => undefined,
    handBack: (t) => log.push('back ' + t),
  }
  const run = drive('r9', d)
  await new Promise((r) => setTimeout(r, 20))
  expect(log).toEqual(['start a', 'start b', 'start reviewer-a'])
  releaseB()
  await run
  expect(log.filter((l) => l === 'start b')).toHaveLength(1)
  expect(log[log.length - 1]).toBe('back All done')
})

test('the mod stands down when the session has taken the run over', async () => {
  const log: string[] = []
  await drive('r10', deps([{ action: 'wait', say: 'in the session' }], log))
  expect(log).toEqual([])
})

test('a take-over cuts off the subagents still running', async () => {
  agentStarted('a1')
  onSessionCommand('tsl next r --json')
  expect(refusal('a1')).toBeUndefined()
  onSessionCommand('tsl next r --take-over --json')
  expect(refusal('a1')).toContain('taken this Truminds run over')
  agentStarted('a2') // started afterwards: the session's own
  expect(refusal('a2')).toBeUndefined()
  expect(refusal(undefined)).toBeUndefined()
  agentEnded('a1')
  expect(refusal('a1')).toBeUndefined()
})

test('a handback to the session says what ended in the background', async () => {
  const prompts: string[] = []
  const d = deps([
    { action: 'run_step', step: 'a', attempt: 1, artifact_path: 'p' },
    { action: 'ask', step: 'b', say: 'Questions' },
  ], [])
  d.handBack = (_t, p) => void prompts.push(p ?? '')
  await drive('r-report', d)
  expect(prompts[0]).toContain('step a (finished)')
})
