import React, { useCallback, useEffect, useState } from 'react';
import { FiAlertCircle, FiCheckCircle, FiClock, FiRotateCcw, FiX } from 'react-icons/fi';
import type { Page } from '../types/page.types';
import { pageVersionApi, type PageVersion } from '../api/pageVersionApi';
import { COLORS, formatUpdatedAt } from './PageTableRow';

export interface PageVersionModalProps {
  page: Page | null;
  onClose: () => void;
  onRestored: (restoredVersionNumber: number, restoredPage: Page) => void;
}

export const PageVersionModal: React.FC<PageVersionModalProps> = ({
  page,
  onClose,
  onRestored,
}) => {
  const [versions, setVersions] = useState<PageVersion[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmRestoreId, setConfirmRestoreId] = useState<string | null>(null);
  const [restoring, setRestoring] = useState(false);

  const loadVersions = useCallback(async () => {
    if (!page) return;
    setLoading(true);
    setError(null);
    try {
      const items = await pageVersionApi.getVersions(page.id);
      setVersions(items);
      setSelectedId((prev) => (prev && items.some((v) => v.id === prev) ? prev : items[0]?.id ?? null));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải lịch sử phiên bản.');
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    if (page) {
      setConfirmRestoreId(null);
      loadVersions();
    }
  }, [page, loadVersions]);

  if (!page) return null;

  const selected = versions.find((v) => v.id === selectedId) ?? versions[0] ?? null;

  const handleConfirmRestore = async () => {
    if (!selected) return;
    setRestoring(true);
    setError(null);
    try {
      const restoredPage = await pageVersionApi.restoreVersion(page.id, selected.id);
      setConfirmRestoreId(null);
      await loadVersions();
      onRestored(selected.versionNumber, restoredPage);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể khôi phục phiên bản.');
    } finally {
      setRestoring(false);
    }
  };

  return (
    <div
      data-testid="page-version-modal"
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
        zIndex: 1050,
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '58rem',
          maxHeight: 'calc(100dvh - 2rem)',
          background: COLORS.surface,
          borderRadius: '1rem',
          boxShadow: 'var(--shadow-lg)',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: '1rem 1.25rem',
            borderBottom: `1px solid ${COLORS.border}`,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <FiClock size={20} color={COLORS.primary} />
            <div>
              <h2 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 700 }}>
                Lịch sử phiên bản — {page.title}
              </h2>
              <div style={{ fontSize: '0.8rem', color: COLORS.muted }}>
                Mỗi lần khôi phục sẽ tạo một phiên bản mới (lịch sử cũ không bị xóa hoặc sửa).
              </div>
            </div>
          </div>
          <button
            type="button"
            aria-label="Đóng lịch sử phiên bản"
            onClick={onClose}
            style={{ border: 'none', background: 'transparent', cursor: 'pointer', color: COLORS.muted }}
          >
            <FiX size={20} />
          </button>
        </div>

        {/* Body */}
        <div
          style={{
            flex: 1,
            minHeight: 0,
            display: 'grid',
            gridTemplateColumns: 'minmax(220px, 280px) minmax(0, 1fr)',
            overflow: 'hidden',
          }}
        >
          {/* Left: Version list */}
          <div
            style={{
              borderRight: `1px solid ${COLORS.border}`,
              overflowY: 'auto',
              padding: '0.75rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.5rem',
              background: COLORS.bgSoft,
            }}
          >
            {loading && versions.length === 0 ? (
              <div style={{ padding: '1.5rem 0.5rem', textAlign: 'center', color: COLORS.muted, fontSize: '0.85rem' }}>
                Đang tải phiên bản...
              </div>
            ) : versions.length === 0 ? (
              <div style={{ padding: '1.5rem 0.5rem', textAlign: 'center', color: COLORS.muted, fontSize: '0.85rem' }}>
                Chưa có phiên bản nào.
              </div>
            ) : (
              versions.map((v, index) => {
                const isSelected = selected?.id === v.id;
                const isLatest = index === 0;
                return (
                  <button
                    key={v.id}
                    type="button"
                    data-testid={`version-item-${v.versionNumber}`}
                    onClick={() => {
                      setSelectedId(v.id);
                      setConfirmRestoreId(null);
                    }}
                    style={{
                      textAlign: 'left',
                      padding: '0.75rem',
                      borderRadius: '0.625rem',
                      border: `1.5px solid ${isSelected ? COLORS.primary : COLORS.border}`,
                      background: isSelected ? COLORS.surface : 'transparent',
                      cursor: 'pointer',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 4,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
                      <strong style={{ fontSize: '0.9rem', color: COLORS.text }}>
                        Version #{v.versionNumber}
                      </strong>
                      <span
                        style={{
                          fontSize: '0.7rem',
                          fontWeight: 600,
                          padding: '0.15rem 0.45rem',
                          borderRadius: 999,
                          background: v.status === 'published' ? COLORS.publishedBg : COLORS.draftBg,
                          color: v.status === 'published' ? COLORS.published : COLORS.draft,
                        }}
                      >
                        {v.status === 'published' ? 'Published' : 'Draft'}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.75rem', color: COLORS.muted }}>
                      {formatUpdatedAt(v.createdAt)}
                      {v.createdBy ? ` • User #${v.createdBy}` : ''}
                    </div>
                    <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginTop: 2 }}>
                      {isLatest && (
                        <span style={{ fontSize: '0.68rem', fontWeight: 600, color: COLORS.primary, background: COLORS.primarySoft, padding: '0.1rem 0.4rem', borderRadius: 4 }}>
                          Mới nhất
                        </span>
                      )}
                      {v.restoreOfVersionId && (
                        <span style={{ fontSize: '0.68rem', fontWeight: 600, color: COLORS.muted, background: COLORS.bgMuted, padding: '0.1rem 0.4rem', borderRadius: 4 }}>
                          Khôi phục từ ID #{v.restoreOfVersionId}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {/* Right: Snapshot Preview & Diff vs Current */}
          <div style={{ overflowY: 'auto', padding: '1rem 1.25rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {error && (
              <div role="alert" style={{ padding: '0.75rem', borderRadius: '0.5rem', background: COLORS.dangerSoft, color: COLORS.danger, fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiAlertCircle size={16} />
                <span>{error}</span>
              </div>
            )}

            {selected ? (
              <>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                  <div>
                    <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700 }}>
                      Chi tiết Snapshot — Version #{selected.versionNumber}
                    </h3>
                    <div style={{ fontSize: '0.8rem', color: COLORS.muted, marginTop: 2 }}>
                      Tạo lúc: {new Date(selected.createdAt).toLocaleString('vi-VN')}
                    </div>
                  </div>

                  {confirmRestoreId === selected.id ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 600, color: COLORS.draft }}>
                        Xác nhận khôi phục v{selected.versionNumber}?
                      </span>
                      <button
                        type="button"
                        onClick={() => setConfirmRestoreId(null)}
                        disabled={restoring}
                        style={{ padding: '0.45rem 0.75rem', borderRadius: '0.5rem', border: `1px solid ${COLORS.border}`, background: COLORS.surface, cursor: 'pointer', fontSize: '0.8rem' }}
                      >
                        Hủy
                      </button>
                      <button
                        type="button"
                        data-testid="confirm-restore-version-btn"
                        onClick={handleConfirmRestore}
                        disabled={restoring}
                        style={{ padding: '0.45rem 0.85rem', borderRadius: '0.5rem', border: 'none', background: COLORS.primary, color: '#fff', fontWeight: 600, cursor: 'pointer', fontSize: '0.8rem' }}
                      >
                        {restoring ? 'Đang khôi phục...' : 'Đồng ý khôi phục'}
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      data-testid="restore-version-btn"
                      onClick={() => setConfirmRestoreId(selected.id)}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 6,
                        padding: '0.5rem 0.9rem',
                        borderRadius: '0.5rem',
                        border: 'none',
                        background: COLORS.primary,
                        color: '#fff',
                        fontWeight: 600,
                        fontSize: '0.825rem',
                        cursor: 'pointer',
                      }}
                    >
                      <FiRotateCcw size={14} />
                      <span>Khôi phục phiên bản này</span>
                    </button>
                  )}
                </div>

                {/* Comparison with current Page */}
                <div
                  style={{
                    border: `1px solid ${COLORS.border}`,
                    borderRadius: '0.75rem',
                    padding: '0.875rem',
                    background: COLORS.bgSoft,
                  }}
                >
                  <div style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.5rem', color: COLORS.text }}>
                    So sánh với bản hiện tại
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', fontSize: '0.8125rem' }}>
                    <div>
                      <span style={{ color: COLORS.muted }}>Tiêu đề hiện tại:</span>{' '}
                      <strong>{page.title}</strong>
                    </div>
                    <div>
                      <span style={{ color: COLORS.muted }}>Tiêu đề v{selected.versionNumber}:</span>{' '}
                      <strong style={{ color: selected.title !== page.title ? COLORS.primary : COLORS.text }}>
                        {selected.title}
                      </strong>
                    </div>
                    <div>
                      <span style={{ color: COLORS.muted }}>Slug hiện tại:</span>{' '}
                      <code>{page.slug || '(trống)'}</code>
                    </div>
                    <div>
                      <span style={{ color: COLORS.muted }}>Slug v{selected.versionNumber}:</span>{' '}
                      <code>{selected.slug || '(trống)'}</code>
                    </div>
                    <div>
                      <span style={{ color: COLORS.muted }}>Trạng thái hiện tại:</span>{' '}
                      <strong>{page.status}</strong>
                    </div>
                    <div>
                      <span style={{ color: COLORS.muted }}>Trạng thái v{selected.versionNumber}:</span>{' '}
                      <strong>{selected.status}</strong>
                    </div>
                  </div>
                </div>

                {/* Snapshot Content */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  <div style={{ fontSize: '0.85rem', fontWeight: 700 }}>
                    Mô tả trong snapshot
                  </div>
                  <div
                    style={{
                      padding: '0.75rem',
                      borderRadius: '0.5rem',
                      border: `1px solid ${COLORS.border}`,
                      fontSize: '0.85rem',
                      color: COLORS.textSecondary,
                    }}
                  >
                    {selected.description || <em>Không có mô tả</em>}
                  </div>

                  <div style={{ fontSize: '0.85rem', fontWeight: 700, marginTop: '0.5rem' }}>
                    Content Blocks ({selected.snapshot?.blocks?.length ?? 0})
                  </div>
                  {selected.snapshot?.blocks?.length ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {selected.snapshot.blocks.map((blk, i) => (
                        <div
                          key={`${blk.id ?? i}-${blk.order_index}`}
                          style={{
                            padding: '0.625rem 0.75rem',
                            borderRadius: '0.5rem',
                            border: `1px solid ${COLORS.border}`,
                            background: COLORS.surface,
                            fontSize: '0.8125rem',
                          }}
                        >
                          <div style={{ fontWeight: 600, marginBottom: 4 }}>
                            #{blk.order_index + 1} · {blk.type.toUpperCase()}
                            {blk.media_id ? ` (Media #${blk.media_id})` : ''}
                          </div>
                          {blk.content && (
                            <div style={{ color: COLORS.muted, whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
                              {blk.content}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div style={{ fontSize: '0.825rem', color: COLORS.muted, display: 'flex', alignItems: 'center', gap: 6 }}>
                      <FiCheckCircle size={14} />
                      <span>Phiên bản này chưa có ContentBlock nào.</span>
                    </div>
                  )}
                </div>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
};
