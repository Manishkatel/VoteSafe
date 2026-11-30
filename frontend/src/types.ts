export type Role = 'student' | 'club' | 'admin'

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  club: { id: number; name: string } | null
}

export type Phase = 'draft' | 'upcoming' | 'open' | 'closed'
export type Method = 'plurality' | 'approval' | 'ranked' | 'yes_no'
export type Kind = 'officer' | 'referendum' | 'poll' | 'award'
export type Visibility = 'live' | 'after_close' | 'manual'
export type Chart = 'bar' | 'column' | 'pie' | 'donut' | 'table'

export interface Option { id: number; label: string; description: string }

export interface ElectionSummary {
  id: number
  title: string
  description: string
  kind: Kind
  method: Method
  max_choices: number
  starts_at: string
  ends_at: string
  results_visibility: Visibility
  results_released: boolean
  chart_type: Chart
  status: 'draft' | 'published' | 'closed'
  phase: Phase
  club_name: string
  results_visible: boolean
  invite_status?: 'pending' | 'used' | 'locked' | 'revoked'
  invited?: number
  voted?: number
}

export interface ElectionDetail extends ElectionSummary {
  options: Option[]
  voter_ids: number[] | null
  turnout: { invited: number; voted: number; eligible: number } | null
}

export interface Tally {
  method: Method
  total_ballots: number
  eligible: number
  turnout_pct: number
  options: { id: number; label: string; votes: number; pct: number }[]
  winner_ids: number[]
  rounds: { round: number; counts: Record<string, number>; eliminated: number[] }[]
  receipts: string[]
}

export interface ResultsResponse {
  election: ElectionSummary & { turnout: { invited: number; voted: number } }
  results: Tally | null
  hidden_reason?: string
}

export interface Notice {
  id: number
  kind: 'invite' | 'results' | 'info'
  title: string
  body: string
  is_read: boolean
  expired: boolean
  created_at: string
  election_id: number | null
  link: string | null
  token?: string
  code: string | null
}

export interface Member {
  id: number
  user_id: number
  full_name: string
  email: string
  is_voting_member: boolean
  joined_at: string
}

export const METHOD_LABEL: Record<Method, string> = {
  plurality: 'Single choice',
  approval: 'Approval',
  ranked: 'Ranked choice',
  yes_no: 'Yes / No',
}
export const KIND_LABEL: Record<Kind, string> = {
  officer: 'Officer election',
  referendum: 'Referendum',
  poll: 'Poll',
  award: 'Award',
}
export const VIS_LABEL: Record<Visibility, string> = {
  live: 'Live',
  after_close: 'After close',
  manual: 'Club releases',
}
