import { Link } from 'react-router-dom';
import { PageTitle } from '../components/Heading';
import { MkAvatar, MkHero } from '../components/Marketing';
import { Badge } from '../components/StatusBadge';
import { BackLink } from '../components/TitleBand';
import { useView } from '../app/ViewContext';

/** Decorative agent tiles of the Business hero (design BizPodBuilder.html). Not data. */
const TILES = ['BA', 'SA', 'DV', 'QA', 'SE', 'UX'];

/**
 * Pod builder (board PodBuilder; SDD-09 §4.11). Release 1 ships this static notice only: X-04 forbids
 * the builder UI in Release 1 (SDD-10 O-05). No API call.
 */
export default function PodBuilder() {
  const { view } = useView();
  if (view !== 'engineer') {
    return (
      <MkHero
        docTitle="Build your own pod"
        back={<BackLink to="/pods">All pods</BackLink>}
        pre={<Badge tone="input">Phase 3 preview, not in Release 1</Badge>}
        title="Build your own pod"
        lead="Pick the AI agents an engagement needs and see the workflows, skills and human roles that come with them. Planned for Phase 3, once Release 1 usage shows which combinations work. Until then, choose one of the ready-made pods."
        actions={
          <Link className="tm-btn btn-primary btn-lg" to="/pods">
            Choose a ready-made pod <span aria-hidden="true">→</span>
          </Link>
        }
        media={
          <div className="pb-tiles" aria-hidden="true">
            {TILES.map((t, i) => (
              <MkAvatar key={t} label={t} tone={i} />
            ))}
          </div>
        }
      />
    );
  }
  return (
    <>
      <div className="title-band on-dark">
        <div className="tm-wrap title-band-inner">
          <div className="pb-notice">
            <strong>Phase 3 preview, not in Release 1.</strong> The pod builder is not part of
            Release 1.
          </div>
        </div>
      </div>
      <div className="page-body">
        <BackLink to="/pods">All pods</BackLink>
        <div className="tm-card pb-card">
          <PageTitle title="Build a pod" className="pb-h1">
            Build a pod
          </PageTitle>
          <p className="body text-2 m-0 pb-text">
            Pick the AI agents an engagement needs and see the workflows, skills and human roles
            that come with them. Planned for Phase 3, once Release 1 usage shows which combinations
            work. Until then, choose a ready-made pod.
          </p>
          <Link className="tm-btn btn-primary self-start" to="/pods">
            Back to pods
          </Link>
        </div>
      </div>
    </>
  );
}
