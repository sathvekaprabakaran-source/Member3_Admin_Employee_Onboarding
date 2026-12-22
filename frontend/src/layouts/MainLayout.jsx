import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import api, { WS_BASE_URL } from '../services/api';

const NAV_ITEMS = [
  { section: 'Overview' },
  { to: '/', label: 'Dashboard', icon: 'bi-grid-1x2-fill', roles: ['super_admin', 'hr_admin', 'doc_officer', 'dept_manager'] },
  { section: 'Talent & Hiring' },
  { to: '/candidates', label: 'Candidates', icon: 'bi-person-lines-fill', roles: ['super_admin', 'hr_admin', 'doc_officer', 'dept_manager'] },
  { to: '/offers', label: 'Offer Letters', icon: 'bi-file-earmark-check-fill', roles: ['super_admin', 'hr_admin'] },
  { to: '/onboarding', label: 'Onboarding', icon: 'bi-diagram-3-fill', roles: ['super_admin', 'hr_admin', 'dept_manager'] },
  { section: 'Workforce & Docs' },
  { to: '/employees', label: 'Employees', icon: 'bi-people-fill', roles: ['super_admin', 'hr_admin', 'doc_officer', 'dept_manager'] },
  { to: '/documents', label: 'Documents', icon: 'bi-folder-check', roles: ['super_admin', 'hr_admin', 'doc_officer'] },
  { to: '/departments', label: 'Departments', icon: 'bi-building-fill', roles: ['super_admin', 'hr_admin', 'dept_manager'] },
  { section: 'Insights & System' },
  { to: '/reports', label: 'Analytics & Reports', icon: 'bi-bar-chart-line-fill', roles: ['super_admin', 'hr_admin', 'dept_manager'] },
  { to: '/notifications', label: 'Notifications', icon: 'bi-bell-fill', roles: ['super_admin', 'hr_admin', 'doc_officer', 'dept_manager'] },
  { to: '/admin', label: 'Users & Audit Log', icon: 'bi-shield-lock-fill', roles: ['super_admin', 'hr_admin'] },
];

export default function MainLayout() {
  const { user, logout, roleName } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [integrationMode, setIntegrationMode] = useState('mock');

  const fetchMeta = () => {
    api.get('/notifications/unread-count').then((r) => setUnreadCount(r.data.unread_count || 0)).catch(() => {});
    api.get('/integrations/status').then((r) => setIntegrationMode(r.data.mode || 'mock')).catch(() => {});
  };

  useEffect(() => {
    fetchMeta();
    let ws;
    try {
      ws = new WebSocket(WS_BASE_URL);
      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          setUnreadCount((c) => c + 1);
          addToast(`${payload.title}: ${payload.message}`, 'info');
        } catch {
          // ignore malformed ws message
        }
      };
    } catch {
      // WebSocket optional when offline
    }
    return () => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.close();
    };
  }, [addToast]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="hr-shell">
      {sidebarOpen && <div className="hr-sidebar-backdrop" onClick={() => setSidebarOpen(false)} />}

      <aside className={`hr-sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="hr-sidebar-brand">
          <div className="hr-brand-icon">
            <i className="bi bi-briefcase-fill" />
          </div>
          <div className="overflow-hidden">
            <div className="fw-bold text-white lh-1">HR Ops Enterprise</div>
            <div className="text-secondary small mt-1" style={{ fontSize: '0.72rem' }}>
              Member 3 • Admin & Onboarding
            </div>
          </div>
        </div>

        <nav className="flex-grow-1 overflow-auto pb-3">
          {NAV_ITEMS.map((item, idx) => {
            if (item.section) {
              return (
                <div key={idx} className="hr-nav-section">
                  {item.section}
                </div>
              );
            }
            if (!item.roles.includes(roleName)) return null;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) => `hr-nav-link ${isActive ? 'active' : ''}`}
                onClick={() => setSidebarOpen(false)}
              >
                <i className={`bi ${item.icon}`} />
                <span className="flex-grow-1">{item.label}</span>
                {item.to === '/notifications' && unreadCount > 0 && (
                  <span className="badge rounded-pill bg-danger">{unreadCount}</span>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-top border-secondary border-opacity-25">
          <div className="d-flex align-items-center justify-content-between small">
            <span className="text-secondary">M1/M2 Link</span>
            <span className={`badge ${integrationMode === 'mock' ? 'bg-warning-subtle text-warning-emphasis' : 'bg-success'}`}>
              {integrationMode === 'mock' ? 'Mock Mode' : 'Live API'}
            </span>
          </div>
        </div>
      </aside>

      <div className="hr-main">
        <header className="hr-topbar">
          <div className="d-flex align-items-center gap-3">
            <button
              className="btn btn-sm btn-outline-secondary d-lg-none"
              onClick={() => setSidebarOpen(true)}
              aria-label="Toggle Menu"
            >
              <i className="bi bi-list fs-5" />
            </button>
            <div className="d-none d-md-flex align-items-center gap-2 text-muted small">
              <i className="bi bi-shield-check text-primary" />
              <span>Enterprise Admin &amp; Employee Onboarding Console</span>
            </div>
          </div>

          <div className="d-flex align-items-center gap-3">
            <button
              className="btn btn-sm btn-light position-relative border"
              onClick={() => navigate('/notifications')}
              title="Notifications"
            >
              <i className="bi bi-bell" />
              {unreadCount > 0 && (
                <span className="position-absolute top-0 start-100 translate-middle badge rounded-pill bg-danger" style={{ fontSize: '0.65rem' }}>
                  {unreadCount}
                </span>
              )}
            </button>

            <div className="d-flex align-items-center gap-2 border-start ps-3">
              <div className="text-end d-none d-sm-block">
                <div className="fw-semibold small lh-sm">{user?.full_name}</div>
                <div className="text-muted" style={{ fontSize: '0.72rem' }}>
                  {user?.role?.display_name}
                </div>
              </div>
              <button className="btn btn-sm btn-outline-danger" onClick={handleLogout} title="Sign Out">
                <i className="bi bi-box-arrow-right" />
              </button>
            </div>
          </div>
        </header>

        <main className="hr-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
