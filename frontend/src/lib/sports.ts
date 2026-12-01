/**
 * Sports NitoMatch knows about. Only badminton has an analysis engine today; the others
 * are listed (greyed out) so the site shows where the project is going. Adding a sport
 * means adding a profile on the backend (court model, ball tracker, events, scoring rules,
 * coaching knowledge): see docs/architecture.md.
 */
export type SportId = 'badminton' | 'tennis' | 'padel' | 'squash' | 'table_tennis' | 'volleyball'

export interface Sport {
  id: SportId
  status: 'available' | 'planned'
  /** route of the analysis app for this sport */
  route?: string
  /** players per side */
  formats: string
  /** what is tracked besides the players */
  object: 'shuttle' | 'ball'
}

export const SPORTS: Sport[] = [
  { id: 'badminton', status: 'available', route: '/badminton', formats: '1v1 · 2v2', object: 'shuttle' },
  { id: 'tennis', status: 'planned', formats: '1v1 · 2v2', object: 'ball' },
  { id: 'padel', status: 'planned', formats: '2v2', object: 'ball' },
  { id: 'squash', status: 'planned', formats: '1v1', object: 'ball' },
  { id: 'table_tennis', status: 'planned', formats: '1v1 · 2v2', object: 'ball' },
  { id: 'volleyball', status: 'planned', formats: '6v6 · 2v2', object: 'ball' },
]
