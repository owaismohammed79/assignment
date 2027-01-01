import { useEffect, useMemo, useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getJson, query } from './api'
import type {
  Dashboard,
  EvidenceItem,
  FilterOptions,
  GeoRow,
  GrantReport,
  GrantSummary,
  MonthlySummary,
  Rankings,
} from './types'
import { FormattedProse } from './formatProse'
import './index.css'

type Tab = 'review' | 'summary' | 'grant'
const PAGE_SIZE = 10

function badgeClass(label: string | null | undefined) {
  return `badge ${(label || '').replace(' ', '')}`
}

function pageCount(total: number) {
  return Math.max(1, Math.ceil(total / PAGE_SIZE))
}

function Pager({
  page,
  total,
  onPage,
}: {
  page: number
  total: number
  onPage: (page: number) => void
}) {
  const pages = pageCount(total)
  if (total <= PAGE_SIZE) return null
  return (
    <div className="pager">
      <button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span>
        Page {page} of {pages}
      </span>
      <button type="button" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </div>
  )
}

function formatPct(value: number | null | undefined) {
  return value == null ? 'n/a' : `${value.toFixed(1)}%`
}

function Mom({ value, direction }: { value: number | null; direction: string }) {
  if (direction === 'n/a' || value == null) return <span className="muted">MoM n/a</span>
  const arrow = direction === 'up' ? '↑' : direction === 'down' ? '↓' : '→'
  return (
    <span className={`delta ${direction}`}>
      {arrow} {value > 0 ? '+' : ''}
      {value.toFixed(1)} pts
    </span>
  )
}

function EvidenceCard({ item, onOpen }: { item: EvidenceItem; onOpen: (item: EvidenceItem) => void }) {
  return (
    <article className="card">
      {/* Why: reviewers need a larger view of the synthetic photo without leaving the grant page. */}
      <button type="button" className="image-button" onClick={() => onOpen(item)}>
        <img src={item.image_url} alt={item.title} />
      </button>
      <strong>{item.title}</strong>
      <p>{item.caption}</p>
      <p className="muted">{item.usage_note}</p>
      <span className="badge">{item.synthetic_tag}</span>
    </article>
  )
}

function GeoTable({ rows }: { rows: GeoRow[] }) {
  if (!rows.length) return <p className="muted">No geographies in this filter.</p>
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Schools</th>
            <th>Participation</th>
            <th>Evidence</th>
            <th>Attendance</th>
            <th>Overall</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.level}-${row.district}-${row.block}`}>
              <td>{row.name}</td>
              <td>{row.total_schools}</td>
              <td>
                {formatPct(row.participation_pct)}{' '}
                <span className={badgeClass(row.indicators.participation?.label)}>
                  {row.indicators.participation?.label}
                </span>
              </td>
              <td>
                {formatPct(row.evidence_pct)}{' '}
                <span className={badgeClass(row.indicators.evidence?.label)}>
                  {row.indicators.evidence?.label}
                </span>
              </td>
              <td>
                {formatPct(row.attendance_pct)}{' '}
                <span className={badgeClass(row.indicators.attendance?.label)}>
                  {row.indicators.attendance?.label}
                </span>
              </td>
              <td>
                <span className={badgeClass(row.overall?.label)}>{row.overall?.label}</span>
                <div className="muted">{row.overall?.reason}</div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function App() {
  const [tab, setTab] = useState<Tab>('review')
  const [month, setMonth] = useState('2025-09')
  const [district, setDistrict] = useState('All')
  const [block, setBlock] = useState('All')
  const [grade, setGrade] = useState('All')
  const [subject, setSubject] = useState('All')
  const [aiOn, setAiOn] = useState(false)
  const [options, setOptions] = useState<FilterOptions | null>(null)
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [rankings, setRankings] = useState<Rankings | null>(null)
  const [summary, setSummary] = useState<MonthlySummary | null>(null)
  const [grants, setGrants] = useState<GrantSummary[]>([])
  const [grantId, setGrantId] = useState('GRANT_AA_2025')
  const [grantMonth, setGrantMonth] = useState('2025-09')
  const [grantReport, setGrantReport] = useState<GrantReport | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [districtPage, setDistrictPage] = useState(1)
  const [blockPage, setBlockPage] = useState(1)
  const [followPage, setFollowPage] = useState(1)
  const [enlarged, setEnlarged] = useState<EvidenceItem | null>(null)

  const filterQuery = useMemo(
    () => query({ month, district, block, grade, subject }),
    [month, district, block, grade, subject],
  )

  useEffect(() => {
    getJson<FilterOptions>(`/api/filters${query({ district })}`)
      .then(setOptions)
      .catch((err: Error) => setError(err.message))
  }, [district])

  useEffect(() => {
    setLoading(true)
    setError('')
    Promise.all([
      getJson<Dashboard>(`/api/dashboard${filterQuery}`),
      getJson<Rankings>(`/api/rankings${query({ month, district, grade, subject })}`),
    ])
      .then(([dash, ranks]) => {
        setDashboard(dash)
        setRankings(ranks)
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false))
  }, [filterQuery, month, district, grade, subject])

  useEffect(() => {
    // Why: a new filter can shrink the ranking, so stale page numbers would show an empty table.
    setDistrictPage(1)
    setBlockPage(1)
    setFollowPage(1)
  }, [month, district, block, grade, subject])

  useEffect(() => {
    if (tab !== 'summary') return
    getJson<MonthlySummary>(`/api/monthly-summary${filterQuery}${filterQuery ? '&' : '?'}ai=${aiOn}`)
      .then(setSummary)
      .catch((err: Error) => setError(err.message))
  }, [tab, filterQuery, aiOn])

  useEffect(() => {
    getJson<{ grants: GrantSummary[] }>('/api/grants')
      .then((payload) => {
        setGrants(payload.grants)
        if (payload.grants[0]) setGrantId(payload.grants[0].grant_id)
      })
      .catch((err: Error) => setError(err.message))
  }, [])

  useEffect(() => {
    if (tab !== 'grant') return
    getJson<GrantReport>(`/api/grants/${grantId}/report?month=${grantMonth}`)
      .then(setGrantReport)
      .catch((err: Error) => setError(err.message))
  }, [tab, grantId, grantMonth])

  return (
    <div className="app">
      <header>
        <div>
          <h1>PBL Program Intelligence</h1>
          <p className="muted">
            Monthly review, risk labels, and grant reporting from the synthetic candidate package.
            Thresholds {dashboard?.thresholds_version || 'v1'}.
          </p>
        </div>
        <label className="toggle">
          <input type="checkbox" checked={aiOn} onChange={(event) => setAiOn(event.target.checked)} />
          AI narrative
        </label>
      </header>

      <div className="tabs">
        <button className={tab === 'review' ? 'active' : ''} onClick={() => setTab('review')}>
          Program review
        </button>
        <button className={tab === 'summary' ? 'active' : ''} onClick={() => setTab('summary')}>
          Monthly summary
        </button>
        <button className={tab === 'grant' ? 'active' : ''} onClick={() => setTab('grant')}>
          Grant report
        </button>
      </div>

      {tab !== 'grant' && (
        <section className="filters">
          <label>
            Month
            <select value={month} onChange={(event) => setMonth(event.target.value)}>
              {(options?.months || ['2025-07', '2025-08', '2025-09']).map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            District
            <select
              value={district}
              onChange={(event) => {
                setDistrict(event.target.value)
                setBlock('All')
              }}
            >
              <option>All</option>
              {(options?.districts || []).map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Block
            <select value={block} onChange={(event) => setBlock(event.target.value)} disabled={district === 'All'}>
              <option>All</option>
              {(options?.blocks || []).map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Grade
            <select value={grade} onChange={(event) => setGrade(event.target.value)}>
              {(options?.grades || ['All', '6', '7', '8']).map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label>
            Subject
            <select value={subject} onChange={(event) => setSubject(event.target.value)}>
              {(options?.subjects || ['All', 'Math', 'Science']).map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
        </section>
      )}

      {error && <p className="error">{error}</p>}
      {loading && tab === 'review' && <p>Loading dashboard…</p>}

      {tab === 'review' && dashboard && (
        <>
          {dashboard.empty ? (
            <p className="panel">No schools match the current filters.</p>
          ) : (
            <>
              <section className="kpis">
                <article className="card">
                  <div className="muted">Total schools</div>
                  <div className="value">{dashboard.kpis.total_schools}</div>
                </article>
                <article className="card">
                  <div className="muted">Participating schools</div>
                  <div className="value">{dashboard.kpis.participating_schools}</div>
                </article>
                <article className="card">
                  <div className="muted">Participation</div>
                  <div className="value">{formatPct(dashboard.kpis.participation_pct)}</div>
                  <Mom {...dashboard.month_over_month.participation_pct} />
                  <div className={badgeClass(dashboard.indicators.participation.label)}>
                    {dashboard.indicators.participation.label}
                  </div>
                </article>
                <article className="card">
                  <div className="muted">Evidence submission</div>
                  <div className="value">{formatPct(dashboard.kpis.evidence_pct)}</div>
                  <Mom {...dashboard.month_over_month.evidence_pct} />
                  <div className={badgeClass(dashboard.indicators.evidence.label)}>
                    {dashboard.indicators.evidence.label}
                  </div>
                </article>
                <article className="card">
                  <div className="muted">Total enrollment</div>
                  <div className="value">{dashboard.kpis.enrollment.toLocaleString()}</div>
                </article>
                <article className="card">
                  <div className="muted">Attendance</div>
                  <div className="value">{dashboard.kpis.attendance.toLocaleString()}</div>
                </article>
                <article className="card" title="Attendance % = attendance ÷ (enrollment × subjects in the filter). Schools that did not run PBL stay in the denominator.">
                  <div className="muted">Attendance %</div>
                  <div className="value">{formatPct(dashboard.kpis.attendance_pct)}</div>
                  <Mom {...dashboard.month_over_month.attendance_pct} />
                  <div className={badgeClass(dashboard.indicators.attendance.label)}>
                    {dashboard.indicators.attendance.label}
                  </div>
                </article>
                <article className="card">
                  <div className="muted">Overall risk</div>
                  <div className="value">{dashboard.overall?.label}</div>
                  <div className="muted">{dashboard.overall?.reason}</div>
                </article>
              </section>

              <section className="panel">
                <h2>Three-month trend</h2>
                <div style={{ width: '100%', height: 280 }}>
                  <ResponsiveContainer>
                    <LineChart data={dashboard.trend}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="month" />
                      <YAxis domain={[0, 100]} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="participation_pct" name="Participation %" stroke="#1f4e79" />
                      <Line type="monotone" dataKey="evidence_pct" name="Evidence %" stroke="#b86b2a" />
                      <Line type="monotone" dataKey="attendance_pct" name="Attendance %" stroke="#2f7d4a" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </section>
            </>
          )}

          {rankings && (
            <>
              <section className="panel">
                <h2>District ranking</h2>
                <GeoTable rows={rankings.districts.slice((districtPage - 1) * PAGE_SIZE, districtPage * PAGE_SIZE)} />
                <Pager page={districtPage} total={rankings.districts.length} onPage={setDistrictPage} />
              </section>
              <section className="panel">
                <h2>Block ranking {district === 'All' ? '(all districts)' : `in ${district}`}</h2>
                <GeoTable rows={rankings.blocks.slice((blockPage - 1) * PAGE_SIZE, blockPage * PAGE_SIZE)} />
                <Pager page={blockPage} total={rankings.blocks.length} onPage={setBlockPage} />
              </section>
              <section className="panel">
                <h2>Needs follow-up</h2>
                <GeoTable rows={rankings.follow_up.slice((followPage - 1) * PAGE_SIZE, followPage * PAGE_SIZE)} />
                <Pager page={followPage} total={rankings.follow_up.length} onPage={setFollowPage} />
              </section>
            </>
          )}
        </>
      )}

      {tab === 'summary' && (
        <section className="panel">
          <h2>Monthly review summary</h2>
          {!summary ? (
            <p>Loading summary…</p>
          ) : (
            <>
              <p>
                Source: <span className="badge">{summary.source}</span>
              </p>
              {summary.fallback_reason && summary.source === 'template' && (
                <p className="muted">Fallback reason: {summary.fallback_reason}</p>
              )}
              <div className="facts">
                <FormattedProse text={summary.narrative} />
              </div>
            </>
          )}
        </section>
      )}

      {tab === 'grant' && (
        <>
          <section className="filters filters-grant">
            <label>
              Grant
              <select value={grantId} onChange={(event) => setGrantId(event.target.value)}>
                {grants.map((grant) => (
                  <option key={grant.grant_id} value={grant.grant_id}>
                    {grant.short_label} — {grant.grant_name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Reporting month
              <select value={grantMonth} onChange={(event) => setGrantMonth(event.target.value)}>
                <option>2025-07</option>
                <option>2025-08</option>
                <option>2025-09</option>
              </select>
            </label>
          </section>
          {!grantReport ? (
            <p>Loading grant report…</p>
          ) : (
            <>
              <section className="grid-2">
                <article className="panel">
                  <h2>Finance</h2>
                  <p>
                    Utilization {grantReport.finance.utilization_pct.toFixed(1)}% vs time elapsed{' '}
                    {grantReport.finance.time_elapsed_pct.toFixed(1)}%
                  </p>
                  <p>{grantReport.finance.pace.reason}</p>
                  <table>
                    <thead>
                      <tr>
                        <th>Budget line</th>
                        <th>Used / approved</th>
                        <th>Utilization</th>
                      </tr>
                    </thead>
                    <tbody>
                      {grantReport.finance.lines.map((line) => (
                        <tr key={line.budget_line}>
                          <td>{line.budget_line}</td>
                          <td>
                            {line.cumulative_utilized_units} / {line.approved_budget_units}
                          </td>
                          <td>{line.utilization_pct.toFixed(1)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </article>
                <article className="panel">
                  <h2>Outcomes</h2>
                  <p>Districts: {grantReport.outcomes.districts.join(', ')}</p>
                  <p>
                    Completion {grantReport.outcomes.completion_pct.toFixed(1)}%{' '}
                    <span className={badgeClass(grantReport.outcomes.badges.completion)}>
                      {grantReport.outcomes.badges.completion}
                    </span>
                  </p>
                  <p>
                    Evidence {grantReport.outcomes.evidence_pct.toFixed(1)}%{' '}
                    <span className={badgeClass(grantReport.outcomes.badges.evidence)}>
                      {grantReport.outcomes.badges.evidence}
                    </span>
                  </p>
                  <p>
                    Attendance {grantReport.outcomes.attendance_pct.toFixed(1)}%{' '}
                    <span className={badgeClass(grantReport.outcomes.badges.attendance)}>
                      {grantReport.outcomes.badges.attendance}
                    </span>
                  </p>
                  <h3>Risk</h3>
                  <p>Money: {grantReport.risk.money_reason}</p>
                  <p>Program results: {grantReport.risk.results_reason}</p>
                </article>
              </section>
              <section className="panel">
                <h2>Milestones</h2>
                <ul>
                  {grantReport.milestones.map((item) => (
                    <li key={item.milestone}>
                      {item.milestone}: {item.status} ({item.owner})
                    </li>
                  ))}
                </ul>
              </section>
              <section className="panel">
                <h2>Evidence assets</h2>
                {grantReport.no_evidence_message && <p>{grantReport.no_evidence_message}</p>}
                <div className="evidence">
                  {grantReport.evidence_assets.map((item) => (
                    <EvidenceCard key={item.record_id} item={item} onOpen={setEnlarged} />
                  ))}
                </div>
                <h2>Synthetic media records</h2>
                <div className="evidence">
                  {grantReport.media_records.map((item) => (
                    <EvidenceCard key={item.record_id} item={item} onOpen={setEnlarged} />
                  ))}
                </div>
              </section>
              <section className="panel">
                <h2>Report-ready grant section</h2>
                <p className="muted">Computed facts. AI is not used for this grant section.</p>
                <div className="facts">
                  <FormattedProse text={grantReport.report.facts} />
                </div>
                <button
                  className="copy"
                  onClick={() => navigator.clipboard.writeText(`${grantReport.report.facts}\n\nSources\n${grantReport.report.sources.join('\n')}`)}
                >
                  Copy report
                </button>
                <h3>Sources / traceability</h3>
                <ul className="sources">
                  {grantReport.report.sources.map((source) => (
                    <li key={source}>{source}</li>
                  ))}
                </ul>
              </section>
            </>
          )}
        </>
      )}

      {enlarged && (
        <div className="lightbox" onClick={() => setEnlarged(null)} role="presentation">
          <figure onClick={(event) => event.stopPropagation()}>
            <img src={enlarged.image_url} alt={enlarged.title} />
            <figcaption>
              <strong>{enlarged.title}</strong>
              <p>{enlarged.caption}</p>
              <button type="button" className="copy" onClick={() => setEnlarged(null)}>
                Close
              </button>
            </figcaption>
          </figure>
        </div>
      )}
    </div>
  )
}
