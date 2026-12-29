const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'
async function request(path, options) {
  let res
  try { res = await fetch(BASE + path, { ...options, signal: AbortSignal.timeout(180000) }) }
  catch { throw new Error('Could not reach the server. Check that the backend is running, then retry.') }
  if (!res.ok) throw new Error(res.status === 404 ? 'Session not found. Run the analysis again.' : `Request failed (${res.status}). Please retry.`)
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
