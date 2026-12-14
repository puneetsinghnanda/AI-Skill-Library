/**
 * Pod presentation (docs/pods-change spec §1, §2): the photo and accent colour of each pod and the
 * role avatars. Presentation only: every word shown comes from the pod data (pods/<id>/pod.yaml).
 */
import aiteam from '../assets/photos/aiteam.jpg';
import hero from '../assets/photos/hero.jpg';
import laptop from '../assets/photos/laptop.jpg';
import planning from '../assets/photos/planning.jpg';
import testing from '../assets/photos/testing.jpg';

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
