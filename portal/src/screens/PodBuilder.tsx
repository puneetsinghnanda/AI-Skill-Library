import { Link } from 'react-router-dom';
import { BackLink, TitleBand } from '../components/TitleBand';

/**
 * Pod builder (board PodBuilder; SDD-09 §4.11). Release 1 ships this static notice only: X-04 forbids
 * the builder UI in Release 1 (SDD-10 O-05). No API call.
 */
export default function PodBuilder() {
  return (
    <>
      <div className="band-amber">
        <div className="tm-wrap preview-strip">
          <strong>Phase 3 preview, not in Release 1.</strong> The pod builder is not part of Release
          1.
        </div>
      </div>
      <TitleBand
        docTitle="Build a pod"
        title="Build a pod"
        back={<BackLink to="/pods">All pods</BackLink>}
        sub="The builder will let you pick the AI agents a client engagement needs and show the workflows, skills and human roles that come with them. It is planned for Phase 3, after Release 1 usage data shows which combinations work. Until then, choose one of the ready-made pods."
      />
      <div className="page-body">
        <Link className="tm-btn btn-primary self-start" to="/pods">
          Back to pods
        </Link>
      </div>
    </>
  );
}
