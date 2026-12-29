import { Link } from 'react-router-dom'
import { useApp } from '../store'
import { Page, Card } from '../ui'
export default function GitHub() {
  const { input, update, busy } = useApp()
  const field = (key, label, type = 'text') => <label>{label}<input type={type} autoComplete="off" disabled={!!busy} value={input[key]} onChange={e => update({ [key]: e.target.value.trim() })} /></label>
  return <Page title="Let your code speak" intro="Choose the repository that best represents your work.">
    <Card title="Repository" light>{field('owner', 'Owner (username or organisation)')}{field('repo', 'Repository name')}
      {field('token', 'Access token (optional, private repositories; read-only)', 'password')}
      {input.owner && input.repo && <a href={`https://github.com/${encodeURIComponent(input.owner)}/${encodeURIComponent(input.repo)}`} target="_blank" rel="noreferrer">Open repository on GitHub</a>}</Card>
    <Card title="What is read"><ul><li>Languages used</li><li>Up to 10 recent commit messages</li><li>The README</li></ul><p>These are signals, not proof of authorship or code quality.</p></Card>
    <Link className="btn" to="/verification">Continue to verification</Link></Page>
}
