import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { get } from '../api'
import { useAuth } from '../auth'
import type { Role } from '../types'
import Logo from './Logo'
import { Icon } from './ui'

const NAV: Record<Role, [string, string][]> = {
  student: [['/student', 'My votes'], ['/inbox', 'Inbox'], ['/verify', 'Verify receipt']],
  club: [['/club', 'Elections'], ['/club/new', 'New election'], ['/club/members', 'Members'],
    ['/verify', 'Verify receipt']],
  admin: [['/admin', 'Overview'], ['/admin/users', 'Users'], ['/admin/elections', 'Elections'],
    ['/admin/audit', 'Audit log']],
}

export default function Layout() {
  const { user, logout } = useAuth()
  const [unread, setUnread] = useState(0)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    if (!user) return
    get<{ unread: number }>('/notifications/').then((d) => setUnread(d.unread)).catch(() => undefined)
  }, [user, location.pathname])

  if (!user) return null
  const links = NAV[user.role]
  const nav = links.map(([to, label]) => (
    <NavLink key={to} to={to} end={to.split('/').length <= 2}>{label}</NavLink>
  ))

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand" aria-label="VoteSafe home">
            <Logo size={34} onDark still />
            <span className="brand-name">Vote<b>Safe</b></span>
          </Link>
          <nav className="nav" aria-label="Main">{nav}</nav>
          <div className="topbar-right">
            <Link to="/inbox" className="icon-btn" aria-label={`Notifications (${unread} unread)`}>
              {Icon.bell}
              {unread > 0 && <span className="dot">{unread}</span>}
            </Link>
            <Link to="/account" className="user-chip" title="Account">
              <span>{user.club?.name ?? user.full_name}</span>
              <span className="role-tag">{user.role}</span>
            </Link>
            <button className="icon-btn" aria-label="Sign out" title="Sign out"
              onClick={async () => { await logout(); navigate('/login') }}>
              {Icon.logout}
            </button>
          </div>
        </div>
        <nav className="mobile-nav" aria-label="Main mobile">{nav}</nav>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="footer">
        <b>VoteSafe</b> · Every vote counted, no vote traced · USM Team 8
      </footer>
    </>
  )
}
