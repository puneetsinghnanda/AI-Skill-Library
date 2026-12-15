/**
 * The five forward-deployed pods (docs/pods-change spec §1, §2) and their presentation: photo,
 * accent colour and role avatars. Every word shown comes from `pods.json`, copied word for word from
 * docs/pods-change/pods.json. The pod list is portal content: the insights pod API (E08/E09) still
 * serves the old pods for history, and the Pods screens and Home do not read it.
 */
import data from './pods.json';
import aiteam from '../assets/photos/aiteam.jpg';
import hero from '../assets/photos/hero.jpg';
import laptop from '../assets/photos/laptop.jpg';
import planning from '../assets/photos/planning.jpg';
import testing from '../assets/photos/testing.jpg';

/** A pod: a forward-deployed team. */
export interface Pod {
  id: string;
  name: string;
  short_name: string;
  description: string | null;
  /** Human roles in display order; the first one leads the pod. */
  team: string[];
  skill_library: { summary: string | null; skills: string[] };
  business_problems: string[];
}

/** The pods in display order. */
export const PODS: readonly Pod[] = data.pods;

/** The pod with this id, or undefined (an old pod id such as brownfield-change-pod included). */
export function findPod(id: string): Pod | undefined {
  return PODS.find((p) => p.id === id);
}

interface PodLook {
  /** index into --tm-pod-accent-N and --tm-pod-glow-N (theme/pods.css) */
  accent: number;
  photo: string;
}

const LOOK: Record<string, PodLook> = {
  'application-modernization-pod': { accent: 0, photo: laptop },
  'enterprise-ai-engineering-pod': { accent: 1, photo: hero },
  'embedding-agentic-workflow-pod': { accent: 2, photo: aiteam },
  'digital-twin-workflow-pod': { accent: 3, photo: testing },
  'qa-agentic-workflow-pod': { accent: 4, photo: planning },
};

/** A pod the portal has no look for (a new pod.yaml) still renders, in the first accent. */
export function podLook(id: string): PodLook {
  return LOOK[id] ?? { accent: 0, photo: laptop };
}

/** Class that sets --pod-accent and --pod-glow for a pod's subtree. */
export function podAccentClass(id: string): string {
  return `pod-accent-${podLook(id).accent}`;
}

const SKIP = new Set(['engineer', '&']);

/**
 * Avatar initials (spec §2; as the designs draw them): "FL" for the FDE Lead, else the first
 * letters of the first two words, ignoring "Engineer", "&" and "/" ("QA / Validation Engineer" →
 * "QV", "AI/ML Engineer" → "AM"). A single word left gives its first two letters
 * ("Performance Engineer" → "PE", "AI Engineer" → "AI").
 */
export function roleInitials(role: string): string {
  if (/\(FDE\) Lead$/.test(role)) return 'FL';
  const words = role.split(/[\s/]+/).filter((w) => w && !SKIP.has(w.toLowerCase()));
  const [a = '', b] = words;
  return (b === undefined ? a.slice(0, 2) : (a[0] ?? '') + (b[0] ?? '')).toUpperCase();
}

/** Avatar colour class for the role at index i (8 colours, spec §2). */
export function avatarClass(i: number, onDark = false): string {
  return `pod-av${onDark ? '-dark' : ''} pod-av-${i % 8}`;
}

/** The skill-library sentence without its "— embedded into…" tail (Home pod card, spec §2.1). */
export function skillSummaryShort(summary: string | null): string {
  return (summary ?? '').split(' — ')[0]?.trim() ?? '';
}

/** "Leads the pod" goes on the first role (spec §1). */
export const LEAD_LABEL = 'Leads the pod';

/** Problems shown on the Home card before "+ N more" (spec §2.1). */
export const HOME_PROBLEMS = 3;
