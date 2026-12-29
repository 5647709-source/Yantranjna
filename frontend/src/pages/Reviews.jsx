import { useEffect, useState } from 'react'
import * as api from '../api'
import { Page, Card, Badge } from '../ui'

export default function Reviews() {
  const [data, setData] = useState({ quarantined_submissions: [], candidate_reviews: [] })
  const [notes, setNotes] = useState({})
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const load = () => api.getPendingReviews().then(setData).catch(e => setErr(e.message))
  useEffect(() => { load() }, [])

  const decideQ = async (id, decision) => {
    setErr(''); setMsg('')
    try {
      await api.decideQuarantine(id, decision, notes[`q-${id}`] || '')
      setMsg(`Quarantined submission #${id} marked ${decision}.`)
      load()
    } catch (e) { setErr(e.message) }
  }

  const decideC = async (id, decision) => {
    setErr(''); setMsg('')
    try {
      await api.decideReview(id, decision, notes[`c-${id}`] || '')
      setMsg(`Candidate review #${id} marked ${decision}.`)
      load()
    } catch (e) { setErr(e.message) }
  }

  const empty = !data.quarantined_submissions.length && !data.candidate_reviews.length

  return <Page title="Human-in-the-Loop Review Queue" intro="Uncertain cases, prompt-injection flags, and manual review requests appear here for human judgment.">
    {msg && <p className="notice">{msg}</p>}
    {err && <p className="notice bad" role="alert">{err}</p>}
    <button className="btn" onClick={load}>Refresh queue</button>

    {empty && <Card><p>No pending reviews right now. Everything in the queue has been resolved.</p></Card>}

    {!!data.quarantined_submissions.length && <Card title="Quarantined Submissions (Sentinel)" light>
      {data.quarantined_submissions.map(q => <div key={q.quarantine_id} style={{ borderTop: '1px solid #999', paddingTop: 12, marginTop: 12 }}>
        <p className="row"><b>Submission #{q.quarantine_id}: {q.github_owner}/{q.github_repo}</b><Badge s="Needs review" /></p>
        <p>Files: {q.resume_filename}, {q.certificate_filename}</p>
        <ul>{q.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        <label>Reviewer note<input value={notes[`q-${q.quarantine_id}`] || ''} onChange={e => setNotes(n => ({ ...n, [`q-${q.quarantine_id}`]: e.target.value }))} /></label>
        <div className="row">
          <button className="btn" onClick={() => decideQ(q.quarantine_id, 'APPROVED')}>Approve</button>
          <button className="link" onClick={() => decideQ(q.quarantine_id, 'REJECTED')}>Reject</button>
        </div>
      </div>)}
    </Card>}

    {!!data.candidate_reviews.length && <Card title="Flagged Candidate Reviews" light>
      {data.candidate_reviews.map(c => <div key={c.review_id} style={{ borderTop: '1px solid #999', paddingTop: 12, marginTop: 12 }}>
        <p className="row"><b>Review #{c.review_id} (Candidate #{c.candidate_id})</b><Badge s="Needs review" /></p>
        <ul>{c.flags.map((f, i) => <li key={i}>{f}</li>)}</ul>
        <label>Reviewer note<input value={notes[`c-${c.review_id}`] || ''} onChange={e => setNotes(n => ({ ...n, [`c-${c.review_id}`]: e.target.value }))} /></label>
        <div className="row">
          <button className="btn" onClick={() => decideC(c.review_id, 'APPROVED')}>Approve</button>
          <button className="link" onClick={() => decideC(c.review_id, 'REJECTED')}>Reject</button>
        </div>
      </div>)}
    </Card>}
  </Page>
}
