import { useEffect, useState, type ReactNode } from 'react';
import { Bell, ChevronRight, Globe, Menu, Search, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import Sidebar from '../page-builder/Sidebar';
import { useAuth } from '../../hooks/useAuth';
import { useSite } from '../../hooks/useSite';
import '../page-builder/styles.css';

export interface AdminLayoutProps {
  breadcrumbLabel?: string;
  children: ReactNode;
}

export default function AdminLayout({
  breadcrumbLabel = 'Quản lý trang',
  children,
}: AdminLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const { user, logoutUser } = useAuth();
  const { sites, activeSite, setActiveSiteId } = useSite();

  const username = user?.username || user?.name || 'User';
  const avatarInitials = username.slice(0, 2).toUpperCase();

  const handleLogout = () => {
    logoutUser();
    navigate('/login', { replace: true });
  };

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && sidebarOpen) {
        setSidebarOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [sidebarOpen]);

  return (
    <div className="app-shell">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="main-area">
        <header className="global-header">
          <button
            type="button"
            className="icon-btn mobile-menu"
            onClick={() => setSidebarOpen(true)}
            aria-label="Mở thanh điều hướng"
          >
            <Menu size={20} />
          </button>

          <div className="breadcrumb">
            <span>CMS Workspace</span>
            <ChevronRight size={14} />
            <strong>{breadcrumbLabel}</strong>
          </div>

          {sites.length > 0 && (
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                background: 'var(--bg-subtle, #F8FAFC)',
                border: '1px solid var(--border-subtle, #E2E8F0)',
                borderRadius: 8,
                padding: '4px 10px',
                marginLeft: 8,
              }}
            >
              <Globe size={14} color="var(--brand-primary, #4F46E5)" />
              <select
                data-testid="site-switcher"
                aria-label="Chọn Website đang quản lý"
                value={activeSite?.id ?? ''}
                onChange={(e) => setActiveSiteId(e.target.value)}
                style={{
                  border: 'none',
                  background: 'transparent',
                  fontSize: '13px',
                  fontWeight: 600,
                  color: 'var(--text-primary, #0F172A)',
                  cursor: 'pointer',
                  outline: 'none',
                  maxWidth: 180,
                }}
              >
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.status === 'active' ? 'active' : s.status})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="global-search">
            <Search size={16} />
            <input
              type="search"
              placeholder="Tìm kiếm trang, nội dung..."
              aria-label="Tìm kiếm trang, nội dung"
            />
          </div>

          <button
            type="button"
            className="icon-btn notification"
            aria-label="Thông báo"
          >
            <Bell size={18} />
            <i />
          </button>

          <div
            className="profile"
            title={`Đang đăng nhập: ${username}`}
          >
            <div className="avatar">{avatarInitials}</div>
            <div>
              <strong>{username}</strong>
            </div>
          </div>

          <button
            type="button"
            className="icon-btn logout-btn"
            onClick={handleLogout}
            title="Đăng xuất khỏi hệ thống"
            aria-label="Đăng xuất"
            style={{
              color: 'var(--status-danger-text, #e11d48)',
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              fontSize: '12px',
              fontWeight: 500,
              cursor: 'pointer',
              marginLeft: 4,
            }}
          >
            <LogOut size={16} />
            <span>Đăng xuất</span>
          </button>
        </header>

        {children}
      </div>
    </div>
  );
}
