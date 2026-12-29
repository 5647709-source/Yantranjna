import { Link } from 'react-router-dom'
export const Page = ({ title, intro, children }) => <><header><h1>{title}</h1><p>{intro}</p></header>{children}</>
export const Card = ({ title, children, light }) => <section className={light ? 'card light' : 'card'}>{title && <h2>{title}</h2>}{children}</section>
const icons = { Completed: '✓', Uploaded: '↑', Added: '↑', Processing: '…', 'Needs review': '!', 'Not started': '○', 'Not available': '–' }
export const Badge = ({ s }) => <span className={'badge ' + s.replace(' ', '-')}>{icons[s]} {s}</span>
export const Empty = ({ text, to, cta }) => <Card><p>{text}</p><Link className="btn" to={to}>{cta}</Link></Card>
export function useSteps({ input, result, record }) {
  const clean = result?.status === 'CLEAN'
  return [
    ['Resume added', !!input.resume, '/evidence'],
    ['Certificate added', !!input.certificate, '/evidence'],
    ['Repository chosen', !!(input.owner && input.repo), '/github'],
    ['Evidence analysed', clean, '/verification'],
    ['Assessment submitted', !!record, '/assessment'],
  ]
}
