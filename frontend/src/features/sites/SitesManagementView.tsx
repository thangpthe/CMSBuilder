import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiAlertTriangle,
  FiCheck,
  FiCheckCircle,
  FiEdit2,
  FiExternalLink,
  FiGlobe,
  FiPlus,
  FiTrash2,
  FiX,
} from 'react-icons/fi';
import { siteApi } from './api/siteApi';
import type { Site, SiteStatus } from './types/site.types';
import { useSite } from '../../hooks/useSite';

const COLORS = {
  primary: 'var(--brand-primary, #4F46E5)',
  primarySoft: 'var(--brand-primary-subtle, #EEF2FF)',
  surface: 'var(--bg-surface, #FFFFFF)',
  text: 'var(--text-primary, #0F172A)',
  muted: 'var(--text-muted, #64748B)',
  border: 'var(--border-subtle, #E2E8F0)',
  bgSoft: 'var(--bg-subtle, #F8FAFC)',
  published: 'var(--status-published-text, #166534)',
  publishedBg: 'var(--status-published-bg, #DCFCE7)',
  draft: 'var(--status-draft-text, #92400E)',
  draftBg: 'var(--status-draft-bg, #FEF3C7)',
  danger: 'var(--status-danger-text, #DC2626)',
  dangerBg: 'var(--status-danger-bg, #FEE2E2)',
};

export const SitesManagementView: React.FC = () => {
  const navigate = useNavigate();
  const { sites, activeSiteId, loading, error, setActiveSiteId, refreshSites } = useSite();

  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingSite, setEditingSite] = useState<Site | null>(null);
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [domain, setDomain] = useState('');
  const [status, setStatus] = useState<SiteStatus>('active');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [deletingSite, setDeletingSite] = useState<Site | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);

  const [toast, setToast] = useState<{ kind: 'success' | 'error'; msg: string } | null>(null);

  const showToast = (kind: 'success' | 'error', msg: string) => {
    setToast({ kind, msg });
    window.setTimeout(() => setToast(null), 3500);
  };

  const openCreate = () => {
    setModalMode('create');
    setEditingSite(null);
    setName('');
    setSlug('');
    setDomain('');
    setStatus('active');
    setFormError(null);
  };

  const openEdit = (site: Site) => {
    setModalMode('edit');
    setEditingSite(site);
    setName(site.name);
    setSlug(site.slug);
    setDomain(site.domain ?? '');
    setStatus(site.status);
    setFormError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setFormError('Tên Website không được để trống.');
      return;
    }
    setSubmitting(true);
    setFormError(null);
    try {
      if (modalMode === 'create') {
        const created = await siteApi.createSite({
          name: name.trim(),
          slug: slug.trim() || undefined,
          domain: domain.trim() || null,
        });
        await refreshSites();
        setActiveSiteId(created.id);
        showToast('success', `Đã tạo Website "${created.name}"`);
      } else if (modalMode === 'edit' && editingSite) {
        const updated = await siteApi.updateSite(editingSite.id, {
          name: name.trim(),
          slug: slug.trim() || undefined,
          domain: domain.trim() ? domain.trim() : null,
          status,
        });
        await refreshSites();
        showToast('success', `Đã cập nhật Website "${updated.name}"`);
      }
      setModalMode(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Không thể lưu Website.';
      setFormError(msg);
      showToast('error', msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingSite) return;
    setDeleteLoading(true);
    try {
      await siteApi.deleteSite(deletingSite.id);
      const deletedName = deletingSite.name;
      setDeletingSite(null);
      await refreshSites();
      showToast('success', `Đã xóa Website "${deletedName}"`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Không thể xóa Website.';
      showToast('error', msg);
    } finally {
      setDeleteLoading(false);
    }
  };

  const handleSelectSite = (site: Site) => {
    setActiveSiteId(site.id);
    showToast('success', `Đang quản lý Website: ${site.name}`);
  };

  return (
    <div
      style={{
        width: '100%',
        maxWidth: '75rem',
        margin: '0 auto',
        padding: '1.5rem',
        color: COLORS.text,
        boxSizing: 'border-box',
      }}
    >
      {/* Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1.5rem',
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: '1.5rem', fontWeight: 700 }}>Quản lý Website (Multi-Site)</h1>
          <p style={{ margin: '0.25rem 0 0', fontSize: '0.875rem', color: COLORS.muted }}>
            Tạo, cấu hình domain và chuyển đổi giữa các Website độc lập thuộc tài khoản của bạn.
          </p>
        </div>

        <button
          type="button"
          data-testid="create-site-btn"
          onClick={openCreate}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.5rem',
            padding: '0.625rem 1.125rem',
            borderRadius: '0.625rem',
            border: 'none',
            background: COLORS.primary,
            color: '#fff',
            fontWeight: 600,
            fontSize: '0.875rem',
            cursor: 'pointer',
          }}
        >
          <FiPlus size={16} />
          <span>Tạo Website mới</span>
        </button>
      </div>

      {/* Error State */}
      {error && (
        <div
          role="alert"
          style={{
            padding: '0.875rem 1rem',
            borderRadius: '0.75rem',
            background: COLORS.dangerBg,
            color: COLORS.danger,
            marginBottom: '1rem',
            fontSize: '0.875rem',
          }}
        >
          {error}
        </div>
      )}

      {/* Loading State */}
      {loading && sites.length === 0 ? (
        <div style={{ padding: '3rem', textAlign: 'center', color: COLORS.muted }}>
          Đang tải danh sách Website...
        </div>
      ) : sites.length === 0 ? (
        <div
          style={{
            background: COLORS.surface,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '1rem',
            padding: '3rem 1.5rem',
            textAlign: 'center',
          }}
        >
          <FiGlobe size={32} color={COLORS.primary} />
          <h3 style={{ margin: '0.75rem 0 0.25rem' }}>Bạn chưa có Website nào</h3>
          <p style={{ margin: '0 0 1.25rem', color: COLORS.muted, fontSize: '0.875rem' }}>
            Hãy tạo Website đầu tiên để bắt đầu xây dựng trang và quản lý phiên bản.
          </p>
          <button
            type="button"
            onClick={openCreate}
            style={{
              padding: '0.625rem 1.25rem',
              borderRadius: '0.625rem',
              border: 'none',
              background: COLORS.primary,
              color: '#fff',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            + Tạo Website đầu tiên
          </button>
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(310px, 1fr))',
            gap: '1rem',
          }}
        >
          {sites.map((site) => {
            const isActiveSelection = site.id === activeSiteId;
            const isSiteActive = site.status === 'active';
            return (
              <div
                key={site.id}
                data-testid={`site-card-${site.slug}`}
                style={{
                  background: COLORS.surface,
                  border: `1.5px solid ${isActiveSelection ? COLORS.primary : COLORS.border}`,
                  borderRadius: '0.875rem',
                  padding: '1.125rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.75rem',
                  boxShadow: isActiveSelection ? '0 4px 14px rgba(79,70,229,0.12)' : 'none',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                      <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 700 }}>{site.name}</h3>
                      {isActiveSelection && (
                        <span
                          style={{
                            fontSize: '0.7rem',
                            fontWeight: 700,
                            padding: '0.15rem 0.5rem',
                            borderRadius: 999,
                            background: COLORS.primarySoft,
                            color: COLORS.primary,
                          }}
                        >
                          Đang chọn
                        </span>
                      )}
                    </div>
                    <code
                      style={{
                        display: 'inline-block',
                        marginTop: 4,
                        fontSize: '0.75rem',
                        background: COLORS.bgSoft,
                        padding: '0.15rem 0.45rem',
                        borderRadius: 6,
                        color: COLORS.muted,
                      }}
                    >
                      /s/{site.slug}
                    </code>
                  </div>

                  <span
                    style={{
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      padding: '0.2rem 0.6rem',
                      borderRadius: 999,
                      background: isSiteActive ? COLORS.publishedBg : COLORS.draftBg,
                      color: isSiteActive ? COLORS.published : COLORS.draft,
                      textTransform: 'capitalize',
                    }}
                  >
                    {site.status}
                  </span>
                </div>

                <div style={{ fontSize: '0.8125rem', color: COLORS.muted }}>
                  <div>
                    <strong>Custom domain:</strong> {site.domain ? site.domain : 'Chưa cấu hình'}
                  </div>
                </div>

                <div
                  style={{
                    marginTop: 'auto',
                    paddingTop: '0.75rem',
                    borderTop: `1px solid ${COLORS.border}`,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '0.5rem',
                    flexWrap: 'wrap',
                  }}
                >
                  <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <button
                      type="button"
                      onClick={() => {
                        handleSelectSite(site);
                        navigate('/pages');
                      }}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 5,
                        padding: '0.45rem 0.75rem',
                        borderRadius: '0.5rem',
                        border: `1px solid ${isActiveSelection ? COLORS.primary : COLORS.border}`,
                        background: isActiveSelection ? COLORS.primarySoft : COLORS.bgSoft,
                        color: isActiveSelection ? COLORS.primary : COLORS.text,
                        fontSize: '0.8rem',
                        fontWeight: 600,
                        cursor: 'pointer',
                      }}
                    >
                      {isActiveSelection ? <FiCheck size={14} /> : <FiExternalLink size={14} />}
                      <span>{isActiveSelection ? 'Mở trang' : 'Chọn & mở trang'}</span>
                    </button>
                  </div>

                  <div style={{ display: 'flex', gap: '0.25rem' }}>
                    <button
                      type="button"
                      title="Chỉnh sửa Website"
                      aria-label={`Chỉnh sửa ${site.name}`}
                      onClick={() => openEdit(site)}
                      style={{
                        border: 'none',
                        background: 'transparent',
                        padding: '0.45rem',
                        borderRadius: '0.5rem',
                        cursor: 'pointer',
                        color: COLORS.muted,
                      }}
                    >
                      <FiEdit2 size={16} />
                    </button>
                    <button
                      type="button"
                      title="Xóa Website"
                      aria-label={`Xóa ${site.name}`}
                      onClick={() => setDeletingSite(site)}
                      style={{
                        border: 'none',
                        background: 'transparent',
                        padding: '0.45rem',
                        borderRadius: '0.5rem',
                        cursor: 'pointer',
                        color: COLORS.danger,
                      }}
                    >
                      <FiTrash2 size={16} />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Edit Site Modal */}
      {modalMode && (
        <div
          role="dialog"
          aria-modal="true"
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem',
            zIndex: 1000,
          }}
        >
          <form
            onSubmit={handleSubmit}
            style={{
              width: '100%',
              maxWidth: '30rem',
              background: COLORS.surface,
              borderRadius: '1rem',
              padding: '1.25rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '1rem',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h2 style={{ margin: 0, fontSize: '1.15rem', fontWeight: 700 }}>
                {modalMode === 'create' ? 'Tạo Website mới' : 'Chỉnh sửa Website'}
              </h2>
              <button
                type="button"
                onClick={() => setModalMode(null)}
                style={{ border: 'none', background: 'transparent', cursor: 'pointer', color: COLORS.muted }}
              >
                <FiX size={20} />
              </button>
            </div>

            {formError && (
              <div style={{ padding: '0.625rem 0.75rem', borderRadius: '0.5rem', background: COLORS.dangerBg, color: COLORS.danger, fontSize: '0.8125rem' }}>
                {formError}
              </div>
            )}

            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.875rem', fontWeight: 600 }}>
              Tên Website *
              <input
                type="text"
                required
                placeholder="VD: Landing Page Marketing"
                value={name}
                onChange={(e) => setName(e.target.value)}
                style={{ padding: '0.6rem 0.75rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}` }}
              />
            </label>

            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.875rem', fontWeight: 600 }}>
              Slug định danh (/s/slug)
              <input
                type="text"
                placeholder="vd: marketing-site (tự tạo nếu để trống)"
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                style={{ padding: '0.6rem 0.75rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}` }}
              />
            </label>

            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.875rem', fontWeight: 600 }}>
              Custom Domain (không bắt buộc)
              <input
                type="text"
                placeholder="vd: docs.example.com"
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                style={{ padding: '0.6rem 0.75rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}` }}
              />
            </label>

            {modalMode === 'edit' && (
              <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.875rem', fontWeight: 600 }}>
                Trạng thái hoạt động
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value as SiteStatus)}
                  style={{ padding: '0.6rem 0.75rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}` }}
                >
                  <option value="active">Active (Hoạt động công khai)</option>
                  <option value="suspended">Suspended (Tạm ngưng công khai)</option>
                  <option value="archived">Archived (Lưu trữ)</option>
                </select>
              </label>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.625rem', marginTop: 4 }}>
              <button
                type="button"
                onClick={() => setModalMode(null)}
                style={{ padding: '0.55rem 1rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}`, background: COLORS.surface, cursor: 'pointer' }}
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={submitting}
                style={{ padding: '0.55rem 1.125rem', borderRadius: '0.5rem', border: 'none', background: COLORS.primary, color: '#fff', fontWeight: 600, cursor: 'pointer' }}
              >
                {submitting ? 'Đang lưu...' : modalMode === 'create' ? 'Tạo Website' : 'Lưu thay đổi'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Delete Site Confirmation Modal */}
      {deletingSite && (
        <div
          role="dialog"
          aria-modal="true"
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.55)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '1rem',
            zIndex: 1000,
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: '28rem',
              background: COLORS.surface,
              borderRadius: '1rem',
              padding: '1.25rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: COLORS.danger, marginBottom: '0.75rem' }}>
              <FiAlertTriangle size={22} />
              <h2 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700 }}>Xác nhận xóa Website</h2>
            </div>
            <p style={{ margin: '0 0 1rem', fontSize: '0.875rem', lineHeight: 1.5, color: COLORS.text }}>
              Bạn có chắc chắn muốn xóa Website <strong>{deletingSite.name}</strong> (<code>/s/{deletingSite.slug}</code>)?
              Hành động này sẽ <strong>xóa vĩnh viễn toàn bộ Pages, Media và lịch sử Page Versions</strong> thuộc Website này và không thể hoàn tác.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.625rem' }}>
              <button
                type="button"
                onClick={() => setDeletingSite(null)}
                disabled={deleteLoading}
                style={{ padding: '0.55rem 1rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}`, background: COLORS.surface, cursor: 'pointer' }}
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleteLoading}
                style={{ padding: '0.55rem 1rem', borderRadius: '0.5rem', border: 'none', background: COLORS.danger, color: '#fff', fontWeight: 600, cursor: 'pointer' }}
              >
                {deleteLoading ? 'Đang xóa...' : 'Xóa vĩnh viễn'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div
          role="status"
          style={{
            position: 'fixed',
            bottom: '1.25rem',
            right: '1.25rem',
            padding: '0.75rem 1rem',
            borderRadius: '0.75rem',
            background: toast.kind === 'success' ? '#0F172A' : COLORS.danger,
            color: '#fff',
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            fontSize: '0.875rem',
            fontWeight: 500,
            zIndex: 1100,
          }}
        >
          <FiCheckCircle size={16} />
          <span>{toast.msg}</span>
        </div>
      )}
    </div>
  );
};
