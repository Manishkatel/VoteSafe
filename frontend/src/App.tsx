import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, homeFor, useAuth } from './auth'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import type { Role } from './types'
import { ForgotPage, LoginPage, RegisterPage, ResetPage } from './pages/AuthPages'
import { AccountPage, InboxPage, ResultsPage, VerifyPage } from './pages/SharedPages'
import StudentHome from './pages/student/StudentHome'
import Vote from './pages/student/Vote'
import ClubHome from './pages/club/ClubHome'
import ElectionForm from './pages/club/ElectionForm'
import ElectionManage from './pages/club/ElectionManage'
import Members from './pages/club/Members'
import { AdminAudit, AdminElections, AdminHome, AdminUsers } from './pages/admin/AdminPages'

/** UX-level route guard. Real enforcement happens in the API (DRF permissions). */
function RequireRole({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return <>{children}</>
}

function PublicOnly({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  return user ? <Navigate to={homeFor(user.role)} replace /> : <>{children}</>
}

function Home() {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  return <Navigate to={user ? homeFor(user.role) : '/login'} replace />
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<PublicOnly><LoginPage /></PublicOnly>} />
          <Route path="/register" element={<PublicOnly><RegisterPage /></PublicOnly>} />
          <Route path="/forgot" element={<PublicOnly><ForgotPage /></PublicOnly>} />
          <Route path="/reset" element={<ResetPage />} />
          <Route element={<RequireRole><Layout /></RequireRole>}>
            <Route path="/student" element={<RequireRole roles={['student']}><StudentHome /></RequireRole>} />
            <Route path="/vote" element={<RequireRole roles={['student']}><Vote /></RequireRole>} />
            <Route path="/inbox" element={<InboxPage />} />
            <Route path="/verify" element={<VerifyPage />} />
            <Route path="/results/:id" element={<ResultsPage />} />
            <Route path="/account" element={<AccountPage />} />
            <Route path="/club" element={<RequireRole roles={['club']}><ClubHome /></RequireRole>} />
            <Route path="/club/new" element={<RequireRole roles={['club']}><ElectionForm /></RequireRole>} />
            <Route path="/club/members" element={<RequireRole roles={['club']}><Members /></RequireRole>} />
            <Route path="/club/elections/:id" element={<RequireRole roles={['club']}><ElectionManage /></RequireRole>} />
            <Route path="/club/elections/:id/edit" element={<RequireRole roles={['club']}><ElectionForm /></RequireRole>} />
            <Route path="/admin" element={<RequireRole roles={['admin']}><AdminHome /></RequireRole>} />
            <Route path="/admin/users" element={<RequireRole roles={['admin']}><AdminUsers /></RequireRole>} />
            <Route path="/admin/audit" element={<RequireRole roles={['admin']}><AdminAudit /></RequireRole>} />
            <Route path="/admin/elections" element={<RequireRole roles={['admin']}><AdminElections /></RequireRole>} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
