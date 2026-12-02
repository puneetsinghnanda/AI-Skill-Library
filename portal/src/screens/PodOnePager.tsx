import { useParams } from 'react-router-dom';
import { usePod, usePodOnePager } from '../api/queries';
import aiteam from '../assets/photos/aiteam.jpg';
import { BackLink } from '../components/TitleBand';
import { PrintSheet } from '../components/Marketing';
import { SafeMarkdown } from '../components/SafeMarkdown';
import { ErrorState, Skeleton } from '../components/States';
import { Badge } from '../components/StatusBadge';
import { localDate, percent } from '../lib/format';

/**
 * Pod one-pager print view (SDD-09 §4.10; design BizPodOnePager.html): the pod's one-pager.md with
 * the current metrics.
 */
export default function PodOnePager() {
  const { podId = '' } = useParams();
  const page = usePodOnePager(podId);
  const pod = usePod(podId);
  const title = pod.data?.data.title ?? 'Pod one-pager';
  const d = page.data?.data;
  return (
    <PrintSheet
      docTitle={`${title} one-pager`}
      back={<BackLink to={`/pods/${podId}`}>Back to the pod</BackLink>}
      photo={aiteam}
      kicker="Pod one-pager"
      title={title}
      badge={
        d?.internal_only ? (
          <Badge tone="input">
            {d.status === 'pilot' ? 'Pilot · internal only' : 'Internal only'}
          </Badge>
        ) : null
      }
      footer={
        page.data ? `Aggregates only · ${localDate(page.data.meta.generated_at) ?? ''}` : null
      }
    >
      {page.isPending ? (
        <Skeleton height={320} />
      ) : page.isError ? (
        <ErrorState error={page.error} />
      ) : (
        <>
          <div className="mk-sheet-md">
            {page.data.data.markdown ? (
              <SafeMarkdown source={page.data.data.markdown} />
            ) : (
              <p className="body text-2 m-0">This pod has no one-pager text yet.</p>
            )}
          </div>
          <div className="stack gap-6">
            <h2 className="mk-sheet-h2">Track record</h2>
            {page.data.data.metrics.status === 'no_data' ? (
              <p className="body text-2 m-0">
                No data yet. A track record appears after 5 completed runs.
              </p>
            ) : (
              <p className="body m-0">
                {percent(page.data.data.metrics.first_try_pass) ?? 'No data yet'} first-try pass ·{' '}
                {page.data.data.metrics.systems_served} systems served ·{' '}
                {page.data.data.metrics.prs_merged} PRs merged
              </p>
            )}
          </div>
        </>
      )}
    </PrintSheet>
  );
}
