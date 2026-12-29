import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useApp } from '../store'
import { Page, Card, Badge } from '../ui'
async function check(f) {
  if (!f.name.toLowerCase().endsWith('.pdf') || (f.type && f.type !== 'application/pdf')) return 'Choose a PDF file.'
  if (!f.size) return 'This file is empty.'
  if (f.size > 5 * 1024 * 1024) return 'This file is over 5 MB. Choose a smaller PDF.'
  if (await f.slice(0, 4).text() !== '%PDF') return 'This file is not a real PDF.'
}
function Drop({ field, title, help }) {
  const { input, update, busy } = useApp()
  const [err, setErr] = useState('')
  const [over, setOver] = useState(false)
  const file = input[field]
  const pick = async f => { if (!f || busy) return; const e = await check(f); setErr(e || ''); if (!e) update({ [field]: f }) }
  return <Card title={title} light><p>{help}</p>
    <label className={over ? 'drop over' : 'drop'} onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
      onDrop={e => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]) }}>
      Drag a PDF here or browse (max 5 MB)
      <input type="file" accept="application/pdf,.pdf" disabled={!!busy} onChange={e => { pick(e.target.files[0]); e.target.value = '' }} /></label>
    {err && <p className="err" role="alert">{err}</p>}
    {file && <p className="row"><span>{file.name} ({(file.size / 1024).toFixed(0)} KB)</span><Badge s="Added" />
      <button className="link" disabled={!!busy} onClick={() => update({ [field]: null })}>Remove</button></p>}
  </Card>
}
export default function Evidence() {
  return <Page title="Evidence Vault" intro="Adding a document does not mean it has been verified.">
    <div className="grid"><Drop field="resume" title="Resume" help="Skills and projects you state are compared with independent evidence." />
      <Drop field="certificate" title="Certificate" help="Checks name match, digital signature and verification link. A missing signature alone does not mean fraud." /></div>
    <Link className="btn" to="/github">Choose repository</Link></Page>
}
