import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { LoadingSpinner } from './components/FeedbackStates';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import MainLayout from './layouts/MainLayout';
import CandidatesPage from './pages/CandidatesPage';
import DashboardPage from './pages/DashboardPage';
import DepartmentsPage from './pages/DepartmentsPage';
import DocumentsPage from './pages/DocumentsPage';
import EmployeesPage from './pages/EmployeesPage';
import LoginPage from './pages/LoginPage';
import NotificationsPage from './pages/NotificationsPage';
import OffersPage from './pages/OffersPage';
import OnboardingPage from './pages/OnboardingPage';
import ReportsPage from './pages/ReportsPage';
import UsersAuditPage from './pages/UsersAuditPage';

function ProtectedRoute({ children, roles }) {
  const { user, loading, roleName } = useAuth();
  if (loading) return <LoadingSpinner label="Verifying session..." />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(roleName)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <MainLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="candidates" element={<CandidatesPage />} />
              <Route path="onboarding" element={<ProtectedRoute roles={['super_admin', 'hr_admin', 'dept_manager']}><OnboardingPage /></ProtectedRoute>} />
              <Route path="documents" element={<ProtectedRoute roles={['super_admin', 'hr_admin', 'doc_officer']}><DocumentsPage /></ProtectedRoute>} />
              <Route path="offers" element={<ProtectedRoute roles={['super_admin', 'hr_admin']}><OffersPage /></ProtectedRoute>} />
              <Route path="employees" element={<EmployeesPage />} />
              <Route path="departments" element={<DepartmentsPage />} />
              <Route path="reports" element={<ProtectedRoute roles={['super_admin', 'hr_admin', 'dept_manager']}><ReportsPage /></ProtectedRoute>} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="admin" element={<ProtectedRoute roles={['super_admin', 'hr_admin']}><UsersAuditPage /></ProtectedRoute>} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
