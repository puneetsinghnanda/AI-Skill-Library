import { useCapabilityMap } from '../api/queries';
import team from '../assets/photos/team.jpg';
import { BackLink } from '../components/TitleBand';
import { CapabilityMapTable } from '../components/CapabilityMapTable';
import { PrintSheet } from '../components/Marketing';
import { EmptyState, ErrorState, Skeleton } from '../components/States';
import { count, localDate, percent } from '../lib/format';

/**
 * Shared capability map print view (SDD-09 §6; design BizCapabilityMap.html): the server's
 * `audience=shared` response, which never carries pilot skills or their count. Users print or save
 * as PDF; there is no public link.
 */
export default function CapabilityMapShare() {
  const map = useCapabilityMap('shared');
  const generated = localDate(map.data?.meta.generated_at) ?? '';
  return (
    <PrintSheet
      docTitle="Capability map to share"
      back={<BackLink to="/insights">Insights</BackLink>}
      photo={team}
      kicker="Capability map"
      title="What Truminds AI delivers"
      lead="Production skills by role and SDLC phase. Aggregates only."
      footer={`Production skills only · aggregates only${generated ? ` · ${generated}` : ''}`}
    >
      {map.isPending ? (
        <Skeleton height={360} />
      ) : map.isError ? (
        <ErrorState error={map.error} />
      ) : (
        <>
          <dl className="mk-sheet-stats">
            <div>
              <dt>Production skills</dt>
              <dd>{count(map.data.data.totals.production_skills) ?? 'No data yet'}</dd>
            </div>
            <div>
              <dt>Evidence-backed cells</dt>
              <dd>{count(map.data.data.totals.evidence_backed_cells) ?? 'No data yet'}</dd>
              <dd className="sub">of {map.data.data.totals.cells_with_skills} cells with skills</dd>
            </div>
            <div>
              <dt>Runs</dt>
              <dd>{count(map.data.data.totals.runs) ?? 'No data yet'}</dd>
            </div>
            <div>
              <dt>First-try pass rate</dt>
              <dd>{percent(map.data.data.totals.first_try_pass) ?? 'No data yet'}</dd>
            </div>
            <div>
              <dt>Client systems served</dt>
              <dd>{count(map.data.data.totals.systems_served) ?? 'No data yet'}</dd>
            </div>
          </dl>
          {map.data.data.rows.length === 0 ? (
            <EmptyState title="No production skills yet">
              The map fills in as skills reach production.
            </EmptyState>
          ) : (
            <CapabilityMapTable map={map.data.data} />
          )}
          <p className="small text-2 m-0">A tick means evidence from at least 5 real steps.</p>
        </>
      )}
    </PrintSheet>
  );
}
