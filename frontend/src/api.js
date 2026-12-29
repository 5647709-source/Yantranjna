const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'
async function request(path, options) {
  let res
  try { res = await fetch(BASE + path, { ...options, signal: AbortSignal.timeout(180000) }) }
  catch { throw new Error('Could not reach the server. Check that the backend is running on ' + BASE + ', then retry.') }
  if (!res.ok) {
    let detail = ''
    try { const body = await res.json(); detail = body?.detail || '' } catch {}
    throw new Error(detail || (res.status === 404 ? 'Not found.' : `Request failed (${res.status}). Please retry.`))
  }
  return res.json()
}
export function analyze({ resume, certificate, owner, repo, token }) {
  const f = new FormData()
  f.append('resume', resume); f.append('certificate', certificate)
  f.append('github_owner', owner); f.append('github_repo', repo)
  if (token) f.append('github_token', token)
  return request('/api/analyze', { method: 'POST', body: f })
}
export const submitAssessment = (session_id, user_answers) =>
  request('/api/submit-assessment', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ session_id, user_answers }) })
export const getConsent = id => request(`/api/candidates/${id}/consent`)
export const saveConsent = (id, payload) =>
  request(`/api/candidates/${id}/consent`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
export const createProof = id => request(`/api/candidates/${id}/proof`, { method: 'POST' })
export const listProofs = () => request('/api/proofs')
export const verifyProofById = proofId => request(`/api/proofs/${encodeURIComponent(proofId)}`)
export const verifyProofTamper = (payload, signature) =>
  request('/api/proofs/verify', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ payload, signature }) })
export const searchEmployers = (skill, minScore = 0) =>
  request(`/api/employers/search?skill=${encodeURIComponent(skill)}&min_score=${encodeURIComponent(minScore)}`)
export const getPendingReviews = () => request('/api/reviews/pending')
export const decideQuarantine = (id, decision, note = '') =>
  request(`/api/reviews/quarantine/${id}/decide`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ decision, note }) })
export const flagCandidate = (id, flags = []) =>
  request(`/api/reviews/candidate/${id}/flag`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ flags }) })
export const decideReview = (id, decision, note = '') =>
  request(`/api/reviews/${id}/decide`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ decision, note }) })
