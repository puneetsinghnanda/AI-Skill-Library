import { useParams } from 'react-router-dom';
import { BackLink } from '../components/TitleBand';
import { PrintSheet } from '../components/Marketing';
import { EmptyState } from '../components/States';
import { Badge } from '../components/StatusBadge';
import { findPod, podLook } from '../content/pods';
import { localDate } from '../lib/format';

/**
 * Pod one-pager print view (SDD-09 §4.10; design BizPodOnePager*.html): the pod's team, skill
 * library and business problems from the pod content (content/pods.json), printable or saved as PDF.
 */
export default function PodOnePager() {
  const { podId = '' } = useParams();
  const p = findPod(podId);
  const title = p?.name ?? 'Pod one-pager';
  return (
    <PrintSheet
      docTitle={`${title} one-pager`}
      back={<BackLink to={`/pods/${podId}`}>Back to the pod</BackLink>}
      photo={podLook(podId).photo}
      kicker="Pod one-pager"
      title={title}
      lead={p?.description ?? undefined}
      badge={<Badge tone="input">Internal only</Badge>}
      footer={p ? `Truminds Software Systems · ${localDate(new Date().toISOString()) ?? ''}` : null}
    >
      {!p ? (
        <EmptyState title="Pod not available">This pod is not in the catalogue.</EmptyState>
      ) : (
        <>
          {p.team.length ? (
            <section className="stack gap-8" aria-labelledby="op-who">
              <h2 className="mk-sheet-h2" id="op-who">
                Who is in the pod
              </h2>
              <ul className="pod-sheet-list">
                {p.team.map((role) => (
                  <li key={role}>{role}</li>
                ))}
              </ul>
            </section>
          ) : null}
          {p.skill_library.summary ? (
            <section className="stack gap-8" aria-labelledby="op-skills">
              <h2 className="mk-sheet-h2" id="op-skills">
                Truminds AI Skill Library
              </h2>
              <p className="body m-0">{p.skill_library.summary}</p>
            </section>
          ) : null}
          {p.business_problems.length ? (
            <section className="stack gap-8" aria-labelledby="op-problems">
              <h2 className="mk-sheet-h2" id="op-problems">
                What business problems does it solve?
              </h2>
              <ul className="pod-sheet-list">
                {p.business_problems.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </section>
          ) : null}
        </>
      )}
    </PrintSheet>
  );
}
