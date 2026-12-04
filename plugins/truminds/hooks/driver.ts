// Mod driver. For a run started with driver "mod", the code, not the model, runs the loop:
// tsl next --all -> a fresh subagent for every open step, side by side (steps whose `after` is
// met together, such as ut and secrev after impl). Each step moves on as soon as its own subagent
// ends (its reviewer, a fix), without waiting for the others: whenever one ends, tsl next --all
// again; steps still running are skipped. It stops at ask / pause_approval / done / stopped and hands back to the main session. Any failure
// also hands back: the run skill's in-session loop (skills/run/SKILL.md) continues the same run
// one step at a time. Pure logic over `Deps`, so a test can stub every effect.

export type Deps = {
  /** Runs tsl with the arguments, resolves its parsed JSON envelope; undefined if unusable. */
  tsl: (args: string[]) => Promise<any | undefined>
  /** Runs tsl and resolves its raw stdout (a brief or a review package); undefined on failure. */
  tslText: (args: string[]) => Promise<string | undefined>
  /** Runs a subagent and resolves when it is done (its final text); rejects if it cannot start.
   *  Several may run at once. */
  spawn: (subagentType: string, prompt: string) => Promise<string>
  /** Plain-language progress line for the engineer. */
  say: (text: string) => void
  /** Give the run back to the main session; `prompt` (optional) is what the model should do. */
  handBack: (text: string, prompt?: string, problem?: boolean) => void
  /** Steps pinned to a forked subagent (progress "forked"). The driver runs only these; any other
   *  step (plan, which asks the user) is the main session's, with its fixes and review. Absent:
   *  every step is the driver's. */
  forked?: string[]
  /** The run state's updated_at when the driver was woken: one failure handback per state. */
  stamp?: string
}

// What the engineer must not see: tsl commands, error codes, retry budgets.
export function plain(text: unknown): string {
  return String(text ?? '')
    .split(/\r?\n/)
    .filter((l) => !/\btsl\b/i.test(l) && !/\bE-[A-Z]{2,}-\d+\b/.test(l))
    .map((l) =>
      l
        .replace(/\s*\((?:attempt |retry )?\d+\s*\/\s*\d+[^)]*\)/gi, '')
        .replace(/\b(?:attempt|retry|retries)\s+\d+\s*(?:\/|of)\s*\d+\b/gi, '')
        .trim(),
    )
    .filter(Boolean)
    .join(' ')
}

const STEP_ACTIONS = ['run_step', 'fix', 'run_reviewer']
const running = new Set<string>() // one driver per run (mutex)
const started = new Set<string>() // run:step:attempt:action, so a step is never started twice
// Every handback has a key and goes out once. A session that cannot act on it (an error, a usage
// limit) ends its turn without changing the run, and the next wake must not prompt it again.
const handedBack = new Set<string>()

// No call stops a subagent, so a take-over cuts off the ones still running: every tool call they
// make from then on is refused, and they cannot write over the session's artifact or review.
const live = new Set<string>()
const revoked = new Set<string>()
export const agentStarted = (id: string): void => void live.add(id)
export const agentEnded = (id: string): void => void (live.delete(id), revoked.delete(id))
/** A shell command the main session is about to run: `tsl next ... --take-over` revokes. */
export function onSessionCommand(command: unknown): void {
  if (typeof command !== 'string' || !/\btsl(\.exe)?\s+next\b[^;&|\n]*\s--take-over\b/.test(command)) return
  for (const id of live) revoked.add(id)
}
export const refusal = (agentId: unknown): string | undefined =>
  typeof agentId === 'string' && revoked.has(agentId)
    ? 'The session has taken this Truminds run over. Stop now: use no more tools.'
    : undefined

export function isDriving(runId: string): boolean {
  return running.has(runId)
}

const continueIn = (runId: string) =>
  `Continue the Truminds run ${runId}: run \`tsl next ${runId} --json\` and follow the /truminds:run loop.`
// After a failure the background cannot go on: the session runs every step that is left.
const takeOver = (runId: string) =>
  `Take over the Truminds run ${runId} in this session: run \`tsl next ${runId} --take-over --json\` once, then follow the /truminds:run loop for every step that is left, background steps included.`

export async function drive(runId: string, d: Deps): Promise<void> {
  if (running.has(runId)) return
  running.add(runId)
  // What the background has finished, told to the session so it never guesses (it did not see
  // these subagents: they are not its own).
  const ended: string[] = []
  const report = () =>
    ended.length
      ? ` Background work that has ended, none of it still running: ${ended.join(', ')}. Do not wait for any of it.`
      : ''
  const back = (key: string, text: string, prompt?: string, problem = false) => {
    if (handedBack.has(`${runId}:${key}`)) return
    handedBack.add(`${runId}:${key}`)
    d.handBack(text, prompt && prompt + report(), problem)
  }
  const failed = (why: string) => back(`fail:${d.stamp ?? ''}:${why}`, why, takeOver(runId), true)
  const ours = (a: any) => !d.forked || d.forked.includes(String(a?.step))
  // Actions whose subagent is running now: key -> the action and its outcome (ok set when it ends).
  const flight = new Map<string, { a: any; p: Promise<unknown>; ok?: boolean }>()
  const keyOf = (a: any) =>
    `${runId}:${a.step}:${a.attempt}:${a.action}:${a.action === 'fix' ? JSON.stringify(a.fix ?? []) : ''}`
  // Wait for one running step to end (or all), drop the ended ones; returns those that could not run.
  const reap = async (all: boolean) => {
    const ps = [...flight.values()].map((e) => e.p)
    if (all) await Promise.all(ps)
    else if (ps.length) await Promise.race(ps)
    const bad: any[] = []
    for (const [k, e] of flight) {
      if (e.ok === undefined) continue
      flight.delete(k)
      if (!e.ok) bad.push(e.a)
    }
    return bad
  }
  const spawnBack = (bad: any[]) =>
    back(
      'spawn:' + bad.map(keyOf).join(','),
      `Step ${bad.map((a) => a.step).join(', ')} could not run in the background, so this session takes it from here.`,
      takeOver(runId),
      true,
    )
  // Wait for everything running; true if a step could not run (handed back).
  const drain = async () => {
    const bad = await reap(true)
    if (bad.length) spawnBack(bad)
    return bad.length > 0
  }
  try {
    for (let guard = 0; guard < 200; guard++) {
      // --all: one instruction per open step (action "batch"); a run-level action comes alone.
      const env = await d.tsl(['next', runId, '--all', '--json'])
      const b = env?.ok === true ? env.data : undefined
      const list: any[] | undefined = b?.action === 'batch' ? b.actions : b ? [b] : undefined
      if (!list?.length) {
        if (flight.size) {
          if (await drain()) return
          continue
        }
        return failed('The run could not go on by itself, so it continues in this session.')
      }
      // The session took the run over: stand down, start nothing more, say nothing.
      if (list.some((a) => a?.action === 'wait')) return
      const steps = list.filter((a) => STEP_ACTIONS.includes(a?.action))
      const session = steps.find((a) => !ours(a))
      if (session) {
        // The main session's step: it runs there (the run skill's loop), never here as well,
        // or both would start the same review. Prompt it once for this exact action.
        if (flight.size) {
          if (await drain()) return
          continue
        }
        return back(
          'session:' + keyOf(session),
          plain(session.say) || 'The run continues in this session.',
          continueIn(runId),
        )
      }
      if (steps.length) {
        // Running now: skip. Started and ended before, yet still open: it did not move on.
        const stuck = steps.find((a) => started.has(keyOf(a)) && !flight.has(keyOf(a)))
        if (stuck) {
          await reap(true)
          return back('stuck:' + keyOf(stuck), `Step ${stuck.step} did not move on, so this session takes it from here.`, takeOver(runId), true)
        }
        const fresh = steps.filter((a) => !flight.has(keyOf(a)))
        for (const a of fresh) {
          started.add(keyOf(a))
          const e: { a: any; p: Promise<unknown>; ok?: boolean } = { a, p: Promise.resolve() }
          e.p = runOne(a, d).then((ok) => {
            e.ok = ok
            const what = a.action === 'run_reviewer' ? `review of ${a.step}` : a.action === 'fix' ? `fix of ${a.step}` : `step ${a.step}`
            ended.push(ok ? `${what} (finished)` : `${what} (could not run)`)
          })
          flight.set(keyOf(a), e)
        }
        if (fresh.length) {
          const say = plain(b.say)
          if (say) d.say(say)
        }
        // Open steps are all running: wait for the first to end, then ask again (its reviewer, a fix).
        let bad = await reap(false)
        if (bad.length) bad = bad.concat(await reap(true))
        if (bad.length) return spawnBack(bad)
        continue
      }
      if (flight.size) {
        // A run-level action while steps run: let them end, the state may change.
        if (await drain()) return
        continue
      }
      const a = list[0]
      const say = plain(a.say)
      switch (a.action) {
        case 'ask':
          return back(
            `ask:${a.step}:${JSON.stringify((a.ask?.questions ?? []).map((q: any) => q?.id))}`,
            say || 'The run needs your answers.',
            `The Truminds run ${runId} needs answers: run \`tsl next ${runId} --json\` and ask the questions in data.ask with AskUserQuestion, as the /truminds:run loop says. Then continue the loop.`,
          )
        case 'pause_approval':
          return back(`pause:${d.stamp ?? ''}`, say || 'The run is waiting for an approval.')
        case 'done':
          return back('done', say || 'The run is finished.')
        default:
          return back(`stop:${a.action}`, say || 'The run has stopped.')
      }
    }
  } catch {
    await reap(true) // let running subagents end before the session takes over
    failed('The run could not go on by itself, so it continues in this session.')
  } finally {
    running.delete(runId)
  }
}

// One step's work in a fresh subagent; true when the subagent ran to its end.
async function runOne(a: any, d: Deps): Promise<boolean> {
  try {
    if (a.action === 'run_reviewer') {
      const pkg = await d.tslText(['review', 'prepare', a.artifact_path, '--json'])
      if (!pkg) return false
      // Same prompt the `review` skill gives the reviewer (skills/review/SKILL.md).
      const header = 'Review package from tsl (artifact, rubric, cited context sections):\n'
      await d.spawn('truminds:reviewer', header + pkg)
      return true
    }
    // run_step carries its runner; fix has none, but a mod run pins one for every step.
    const context = a.runner?.context ?? 'artifacts'
    const brief = await d.tslText(['step', 'brief', a.artifact_path, '--context', context])
    if (!brief || !brief.startsWith('# Step brief')) return false
    // A fix round changes only what each item names, as the run skill says for the session.
    const fix = a.action === 'fix' && Array.isArray(a.fix) && a.fix.length
      ? '\n\n## Fix only these items (no full rewrite)\n' +
        a.fix.map((f: unknown) => '- ' + (typeof f === 'string' ? f : JSON.stringify(f))).join('\n') +
        '\n'
      : ''
    await d.spawn('truminds:step-runner', brief + fix)
    return true
  } catch {
    return false
  }
}
