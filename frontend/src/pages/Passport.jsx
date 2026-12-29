import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import * as api from '../api'
import { useApp } from '../store'
import { Page, Card, Empty, Badge } from '../ui'

export default function Passport() {
  const { record: r } = useApp()
  const skills = r ? Object.keys(r.skill_scores || {}) : []
  const [shareName, setShareName] = useState(true)
  const [shareCollege, setShareCollege] = useState(false)
  const [college, setCollege] = useState('')
  const [sharedSkills, setSharedSkills] = useState([])
  const [proof, setProof] = useState(null)
  const [tamper, setTamper] = useState(null)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [working, setWorking] = useState(false)

  useEffect(() => {
    if (!r) return
    setSharedSkills(skills)
    api.getConsent(r.id).then(c => {
      if (c.updated_at) {
        setShareName(!!c.share_name)
        setShareCollege(!!c.share_college)
        setCollege(c.college || '')
        setSharedSkills(c.shared_skills || [])
      }
    }).catch(() => {})
  }, [r?.id])

  if (!r) return <Page title="Skill Passport"><Empty text="Complete evidence analysis and the assessment first." to="/" cta="See your next step" /></Page>

  const toggleSkill = s => setSharedSkills(prev => prev.includes(s) ? prev.filter(x => x !== s) : [...prev, s])

  const saveAndIssue = async () => {
    setWorking(true); setErr(''); setMsg(''); setTamper(null)
    try {
      await api.saveConsent(r.id, { share_name: shareName, share_college: shareCollege, college: college.trim() || null, shared_skills: sharedSkills })
      const issued = await api.createProof(r.id)
      setProof(issued)
      setMsg('Consent saved and cryptographically signed Proof Card issued!')
    } catch (e) { setErr(e.message) } finally { setWorking(false) }
  }

  const runTamperTest = async () => {
    if (!proof) return
    setWorking(true); setErr('')
    try {
      const fake = { ...proof.payload, overall_status: 'TAMPERED_BY_ATTACKER' }
      const res = await api.verifyProofTamper(fake, proof.signature)
      setTamper(res)
    } catch (e) { setErr(e.message) } finally { setWorking(false) }
  }

  const flagForReview = async () => {
    setWorking(true); setErr(''); setMsg('')
    try {
      const res = await api.flagCandidate(r.id, ['Candidate requested manual review'])
      setMsg(`Queued for human review (#${res.review_id}).`)
    } catch (e) { setErr(e.message) } finally { setWorking(false) }
  }

  return <Page title="Skill Passport" intro="A clearer picture of what you can demonstrate — with privacy control and tamper-proof signing.">
    <section className="card light passport"><h2>{r.candidate_name}</h2>
      <p>Record #{r.id}{r.created_at && `, issued ${new Date(r.created_at).toLocaleDateString()}`}</p>
      <p>{r.one_line_description}</p>
      {Object.entries(r.skill_scores).map(([k, v]) => <div key={k}><p className="row"><b>{k}</b><span>{v}/100</span></p><progress max="100" value={v} aria-label={k} /></div>)}</section>

    <Card title="Privacy-first disclosure & signing" light>
      <p>Choose exactly what employers can see before issuing a signed Proof Card.</p>
      <label className="check"><input type="checkbox" checked={shareName} onChange={e => setShareName(e.target.checked)} />Share my name</label>
      <label className="check"><input type="checkbox" checked={shareCollege} onChange={e => setShareCollege(e.target.checked)} />Share my college</label>
      {shareCollege && <label>College name<input value={college} onChange={e => setCollege(e.target.value)} placeholder="e.g. MITACSC Pune" /></label>}
      <p><b>Skills to disclose:</b></p>
      {skills.length ? skills.map(s => <label className="check" key={s}><input type="checkbox" checked={sharedSkills.includes(s)} onChange={() => toggleSkill(s)} />{s} ({r.skill_scores[s]}/100)</label>) : <p>No scored skills yet.</p>}
      <div className="row" style={{ marginTop: 12 }}>
        <button className="btn" disabled={working} onClick={saveAndIssue}>Save consent &amp; sign Proof Card</button>
        <button className="link" disabled={working} onClick={flagForReview}>Request human review</button>
      </div>
      {msg && <p className="notice" style={{ marginTop: 12 }}>{msg}</p>}
      {err && <p className="err">{err}</p>}
    </Card>

    {proof && <Card title="Signed Proof Card (Ed25519 + SHA-256)">
      <p className="row"><span><b>Proof ID:</b> <code>{proof.proof_id}</code></span><Badge s="Completed" /></p>
      <p><b>Overall status:</b> {proof.payload.overall_status}</p>
      <p><b>SHA-256 Hash:</b> <code style={{ wordBreak: 'break-all' }}>{proof.data_hash}</code></p>
      <p><b>Disclosed preview:</b></p>
      <pre style={{ background: '#242D1C', padding: 12, borderRadius: 10, overflowX: 'auto', fontSize: 12 }}>{JSON.stringify(proof.payload, null, 2)}</pre>
      <div className="row">
        <button className="btn" disabled={working} onClick={runTamperTest}>Simulate tamper attack</button>
        <Link className="link" to="/employers">Open Employer Verification Portal</Link>
      </div>
      {tamper && <p className={tamper.tampered ? 'notice bad' : 'notice'} style={{ marginTop: 12 }}>
        {tamper.tampered ? 'TAMPER DETECTED — signature verification failed after altering the record!' : 'Signature valid.'}
      </p>}
    </Card>}

    <Card title="What this does not prove"><p>{r.limitations}</p></Card>
    <Card title="How scores work"><p>Assessment up to 50, GitHub evidence up to 35 (10 less if red flags are found), verified matching certificate up to 15. Scores are indicators, not a guarantee of competence.</p></Card></Page>
}
