import { useMemo, useState, useEffect, useCallback, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Check,
  Monitor,
  Smartphone,
  Tablet,
  X,
  ExternalLink,
  AlertTriangle,
} from 'lucide-react';

import Sidebar from '../../components/page-builder/Sidebar';
import Topbar from '../../components/page-builder/Topbar';
import BlockEditor from '../../components/page-builder/BlockEditor';
import SettingsPanel from '../../components/page-builder/SettingsPanel';
import { initialBlocks } from '../../components/page-builder/data/initialBlocks';
import pageService from '../../services/pageService';
import blockService, { type PageBlockDto } from '../../services/blockService';
import { useSite } from '../../hooks/useSite';
import type {
  Block,
  BlockType,
  PreviewSize,
  PageDraft,
  TextHeadingLevel,
} from '../../types/pageBuilder';
import { extractYouTubeId, isValidVideoUrl } from '../../utils/slugify';

import '../../components/page-builder/styles.css';

const DEFAULT_STORAGE_KEY = 'cmsbuilder-page-draft';
const DEFAULT_TITLE = 'Giới thiệu sản phẩm mới | CMSBuilder';
const DEFAULT_SLUG = 'gioi-thieu-san-pham-moi';
const DEFAULT_DESCRIPTION =
  'Khám phá các tính năng đột phá của nền tảng CMSBuilder thông minh. Tối ưu hóa quy trình quản trị nội dung, nâng cao hiệu suất và trải nghiệm người dùng.';

const makeId = (): string =>
  `${Date.now()}-${Math.random().toString(16).slice(2, 7)}`;

function getDraftStorageKey(pageId: string | null, pageSlug: string | null): string {
  if (pageId) return `${DEFAULT_STORAGE_KEY}-id-${pageId}`;
  if (pageSlug) return `${DEFAULT_STORAGE_KEY}-slug-${pageSlug.replace(/^\/+/, '')}`;
  return DEFAULT_STORAGE_KEY;
}

function readDraft(key: string): PageDraft | null {
  try {
    const saved = localStorage.getItem(key);
    if (saved) {
      return JSON.parse(saved) as PageDraft;
    }
  } catch {
    // Fallback
  }
  return null;
}

const VALID_HEADING_LEVELS: TextHeadingLevel[] = ['h1', 'h2', 'h3', 'p'];

function mapBackendBlockToUi(dto: PageBlockDto): Block {
  const id = `db-${dto.id}`;
  if (dto.type === 'text') {
    let content = dto.content || '';
    let body = '';
    let level: TextHeadingLevel = 'p';

    if (content.trim().startsWith('{')) {
      try {
        const parsed = JSON.parse(content) as {
          content?: unknown;
          body?: unknown;
          level?: unknown;
        };
        if (parsed && typeof parsed === 'object') {
          content = typeof parsed.content === 'string' ? parsed.content : '';
          body = typeof parsed.body === 'string' ? parsed.body : '';
          if (
            typeof parsed.level === 'string' &&
            VALID_HEADING_LEVELS.includes(parsed.level as TextHeadingLevel)
          ) {
            level = parsed.level as TextHeadingLevel;
          } else {
            level = 'h2';
          }
        }
      } catch {
        // Plain text fallback
      }
    }

    return {
      id,
      backendId: dto.id,
      type: 'text',
      label: 'Văn bản',
      content,
      body,
      level,
    };
  }

  if (dto.type === 'image') {
    return {
      id,
      backendId: dto.id,
      type: 'image',
      label: 'Hình ảnh',
      src: dto.url || '',
      alt: dto.original_filename || 'Hình ảnh minh họa',
      caption: dto.content || '',
      mediaId: dto.media_id ?? null,
    };
  }

  return {
    id,
    backendId: dto.id,
    type: 'video',
    label: 'Video',
    url: dto.content || dto.url || '',
    title: 'Video',
  };
}

// PB-02: Removed createPlaceholderPngFile() — no longer auto-upload placeholder images.

function extractApiErrorMessage(err: unknown, fallback: string): string {
  if (err && typeof err === 'object' && 'response' in err) {
    const resp = (err as { response?: { data?: { detail?: unknown } } }).response;
    const detail = resp?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}

export default function PageBuilderPage() {
  const { activeSite } = useSite();
  const [searchParams, setSearchParams] = useSearchParams();
  const pageId = searchParams.get('id');
  const pageSlug = searchParams.get('slug');
  const numericQueryId = pageId && /^\d+$/.test(pageId) ? Number(pageId) : null;
  const [currentPageId, setCurrentPageId] = useState<number | null>(numericQueryId);
  const initialBackendBlockIdsRef = useRef<number[]>([]);
  const storageKey = useMemo(() => getDraftStorageKey(pageId, pageSlug), [pageId, pageSlug]);

  const initialDraft = useMemo(() => readDraft(storageKey), [storageKey]);

  // Tải bản nháp từ LocalStorage nếu có
  const [blocks, setBlocks] = useState<Block[]>(() =>
    initialDraft && Array.isArray(initialDraft.blocks) && initialDraft.blocks.length > 0
      ? initialDraft.blocks
      : initialBlocks
  );

  const [selectedId, setSelectedId] = useState<string>(() =>
    initialDraft && Array.isArray(initialDraft.blocks) && initialDraft.blocks.length > 0
      ? initialDraft.blocks[0].id
      : initialBlocks[0]?.id ?? ''
  );

  const [title, setTitle] = useState<string>(() => initialDraft?.title || DEFAULT_TITLE);
  const [slug, setSlug] = useState<string>(() => initialDraft?.slug || pageSlug?.replace(/^\/+/, '') || DEFAULT_SLUG);
  const [description, setDescription] = useState<string>(() => initialDraft?.description || DEFAULT_DESCRIPTION);
  const [lastSaved, setLastSaved] = useState<string | null>(() => initialDraft?.updatedAt || null);
  const [draftStatus, setDraftStatus] = useState<'draft' | 'published'>(() => initialDraft?.status || 'draft');
  const hydratedKeyRef = useRef<string>(storageKey);

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [toast, setToast] = useState('');
  const [toastType, setToastType] = useState<'success' | 'error'>('success');
  const [preview, setPreview] = useState(false);
  const [previewSize, setPreviewSize] = useState<PreviewSize>('desktop');

  const notify = (message: string, type: 'success' | 'error' = 'success'): void => {
    setToastType(type);
    setToast(message);
    const win = window as Window & { __cmsToast?: number };
    win.clearTimeout(win.__cmsToast);
    win.__cmsToast = win.setTimeout(() => setToast(''), 3200);
  };

  const updateBlock = (id: string, changes: Partial<Block>): void => {
    setBlocks((old) =>
      old.map((block) =>
        block.id === id ? ({ ...block, ...changes } as Block) : block
      )
    );
  };

  const deleteBlock = (id: string): void => {
    const remainingBlocks = blocks.filter((block) => block.id !== id);
    setBlocks(remainingBlocks);

    if (selectedId === id) {
      setSelectedId(remainingBlocks[0]?.id ?? '');
    }

    notify('Đã xóa khối nội dung');
  };

  const moveBlock = (index: number, direction: number): void => {
    setBlocks((old) => {
      const next = [...old];
      const target = index + direction;

      if (target < 0 || target >= next.length) {
        return old;
      }

      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  };

  const duplicateBlock = (block: Block): void => {
    const copy = {
      ...block,
      id: makeId(),
      backendId: undefined,
      label: `${block.label} (bản sao)`,
    } as Block;

    setBlocks((old) => {
      const index = old.findIndex((item) => item.id === block.id);
      const next = [...old];
      next.splice(index + 1, 0, copy);
      return next;
    });

    setSelectedId(copy.id);
    notify('Đã nhân bản khối nội dung');
  };

  const addBlock = (type: BlockType): void => {
    const common = {
      id: makeId(),
      type,
      label:
        type === 'text'
          ? 'Văn bản'
          : type === 'image'
            ? 'Hình ảnh'
            : 'Video',
    };

    let block: Block;

    if (type === 'text') {
      block = {
        ...common,
        type: 'text',
        content: 'Nhập tiêu đề của bạn tại đây',
        body: 'Bắt đầu viết nội dung của bạn...',
        level: 'h2',
      };
    } else if (type === 'image') {
      block = {
        ...common,
        type: 'image',
        src: '',
        alt: 'Hình ảnh minh họa',
        caption: 'Thêm chú thích cho hình ảnh',
      };
    } else {
      block = {
        ...common,
        type: 'video',
        url: '',
        title: 'Video mới',
      };
    }

    setBlocks((old) => [...old, block]);
    setSelectedId(block.id);
    notify('Đã thêm khối nội dung mới');
  };

  // Đồng bộ nạp dữ liệu trang khi ?id=... hoặc ?slug=... thay đổi
  useEffect(() => {
    let active = true;
    const saved = readDraft(storageKey);

    if (numericQueryId !== null) {
      setCurrentPageId(numericQueryId);
    }

    if (hydratedKeyRef.current !== storageKey) {
      hydratedKeyRef.current = storageKey;
      if (saved && !numericQueryId && !pageSlug) {
        setBlocks(Array.isArray(saved.blocks) && saved.blocks.length > 0 ? saved.blocks : initialBlocks);
        setSelectedId(saved.blocks?.[0]?.id ?? initialBlocks[0]?.id ?? '');
        setTitle(saved.title || DEFAULT_TITLE);
        setSlug(saved.slug || DEFAULT_SLUG);
        setDescription(saved.description || DEFAULT_DESCRIPTION);
        setLastSaved(saved.updatedAt || null);
        setDraftStatus(saved.status || 'draft');
        return () => {
          active = false;
        };
      }
    }

    async function hydrateFromBackend() {
      if (numericQueryId === null && !pageSlug) return;

      try {
        let targetId = numericQueryId;
        if (targetId === null && pageSlug) {
          const listRes = await pageService.getPages(0, 100);
          if (!active) return;
          const normalizedSlug = pageSlug.replace(/^\/+/, '').toLowerCase();
          const matched = listRes.items.find(
            (p) => (p.slug || '').replace(/^\/+/, '').toLowerCase() === normalizedSlug
          );
          if (matched) {
            targetId = matched.id;
          }
        }

        if (targetId === null) return;

        const detail = await pageService.getPageById(targetId);
        if (!active) return;

        setCurrentPageId(detail.id);
        setTitle(detail.title);
        setSlug((detail.slug || '').replace(/^\/+/, ''));
        setDescription(detail.description || '');
        setDraftStatus(detail.status === 'published' ? 'published' : 'draft');

        const sortedDtos = Array.isArray(detail.blocks)
          ? [...detail.blocks].sort((a, b) => a.order_index - b.order_index || a.id - b.id)
          : [];

        initialBackendBlockIdsRef.current = sortedDtos.map((b) => b.id);

        if (sortedDtos.length > 0) {
          const mappedBlocks = sortedDtos.map(mapBackendBlockToUi);
          setBlocks(mappedBlocks);
          setSelectedId(mappedBlocks[0]?.id ?? '');
        } else if (saved && Array.isArray(saved.blocks) && saved.blocks.length > 0) {
          setBlocks(saved.blocks);
          setSelectedId(saved.blocks[0].id);
        }
      } catch {
        // Fallback to localStorage draft if backend is unreachable
        if (!active || !saved) return;
        setBlocks(Array.isArray(saved.blocks) && saved.blocks.length > 0 ? saved.blocks : initialBlocks);
        setSelectedId(saved.blocks?.[0]?.id ?? initialBlocks[0]?.id ?? '');
        setTitle(saved.title || DEFAULT_TITLE);
        setSlug(saved.slug || pageSlug?.replace(/^\/+/, '') || DEFAULT_SLUG);
        setDescription(saved.description || DEFAULT_DESCRIPTION);
      }
    }

    hydrateFromBackend();

    return () => {
      active = false;
    };
  }, [storageKey, numericQueryId, pageSlug]);

  // Tự động lưu bản nháp (bao gồm thứ tự block) vào localStorage khi có thay đổi
  useEffect(() => {
    try {
      const draftData: PageDraft = {
        blocks,
        title,
        slug,
        description,
        updatedAt: lastSaved || '',
        status: draftStatus,
      };
      localStorage.setItem(storageKey, JSON.stringify(draftData));
    } catch {
      // Ignore storage quota errors
    }
  }, [blocks, title, slug, description, lastSaved, draftStatus, storageKey]);

  const syncToBackend = useCallback(async (): Promise<{ pageId: number; slug: string }> => {
    const cleanTitle = title.trim() || DEFAULT_TITLE;
    const cleanDescription = description.trim() || null;
    const cleanSlug = slug.trim().replace(/^\/+|\/+$/g, '').toLowerCase();

    let targetPageId = currentPageId;
    let savedSlug = cleanSlug;

    if (targetPageId === null) {
      const createdPage = await pageService.createPage({
        ...(activeSite?.id ? { site_id: Number(activeSite.id) } : {}),
        title: cleanTitle,
        description: cleanDescription,
        ...(cleanSlug ? { slug: cleanSlug } : {}),
      } as Parameters<typeof pageService.createPage>[0]);

      targetPageId = createdPage.id;
      savedSlug = (createdPage.slug || cleanSlug).replace(/^\/+/, '');
      setCurrentPageId(targetPageId);

      const nextParams: Record<string, string> = { id: String(targetPageId) };
      if (savedSlug) nextParams.slug = savedSlug;
      setSearchParams(nextParams, { replace: true });
    } else {
      const updatedPage = await pageService.updatePage(targetPageId, {
        title: cleanTitle,
        description: cleanDescription,
        ...(cleanSlug ? { slug: cleanSlug } : {}),
      });
      savedSlug = (updatedPage.slug || cleanSlug).replace(/^\/+/, '');
    }

    // PB-01 + PB-02: Filter out unconfigured blocks before syncing.
    // - Video Block with empty URL → skip (don't send to backend)
    // - Image Block without mediaId and without external src → skip
    // This ensures no empty/placeholder data is sent to the backend.
    const blocksToSync = blocks.filter((b) => {
      if (b.type === 'video' && !b.url.trim()) return false;
      if (b.type === 'image' && !b.mediaId && !b.src.trim()) return false;
      return true;
    });

    // PB-03: Xóa các block đã bị xóa khỏi UI hoặc bị lọc bỏ.
    // Use idempotent deletion: ignore 404 errors (block may already be deleted).
    const currentBackendIds = new Set(
      blocksToSync
        .map((b) => b.backendId)
        .filter((id): id is number => typeof id === 'number')
    );

    for (const oldId of initialBackendBlockIdsRef.current) {
      if (!currentBackendIds.has(oldId)) {
        try {
          await blockService.deleteBlock(targetPageId, oldId);
        } catch (deleteErr: unknown) {
          // PB-03: Idempotent deletion — ignore 404 (already deleted)
          const status = (deleteErr as { response?: { status?: number } })?.response?.status;
          if (status !== 404) {
            throw deleteErr;
          }
        }
      }
    }

    // PB-03: Tạo mới hoặc cập nhật từng block.
    // Key improvement: Update backendId in state IMMEDIATELY after each successful operation.
    // This prevents duplicate creation on retry if a later block fails.
    const syncedBackendIds: number[] = [];
    const failedBlockLabels: string[] = [];
    let hasPartialFailure = false;

    for (let i = 0; i < blocksToSync.length; i += 1) {
      const block = blocksToSync[i];

      try {
        if (block.type === 'text') {
          const serializedContent = JSON.stringify({
            content: block.content,
            body: block.body,
            level: block.level,
          });

          const dto = block.backendId
            ? await blockService.updateBlock(targetPageId, block.backendId, {
                content: serializedContent,
                order_index: i,
              })
            : await blockService.createBlock(targetPageId, {
                type: 'text',
                content: serializedContent,
                order_index: i,
              });

          syncedBackendIds.push(dto.id);

          // PB-03: Immediately persist backendId so retry won't duplicate
          if (!block.backendId || block.backendId !== dto.id) {
            const dtoId = dto.id;
            setBlocks((prev) =>
              prev.map((b) => (b.id === block.id ? { ...b, backendId: dtoId } as Block : b))
            );
          }
        } else if (block.type === 'image') {
          // PB-02: Only sync images that have a real mediaId (user-uploaded).
          // Images with only external src URL are stored as content.
          const mediaIdToUse = block.mediaId ?? undefined;
          const imageContent = block.caption || block.alt || null;

          if (mediaIdToUse) {
            const dto = block.backendId
              ? await blockService.updateBlock(targetPageId, block.backendId, {
                  content: imageContent,
                  media_id: mediaIdToUse,
                  order_index: i,
                })
              : await blockService.createBlock(targetPageId, {
                  type: 'image',
                  content: imageContent,
                  media_id: mediaIdToUse,
                  order_index: i,
                });

            syncedBackendIds.push(dto.id);

            if (!block.backendId || block.backendId !== dto.id) {
              const dtoId = dto.id;
              setBlocks((prev) =>
                prev.map((b) => (b.id === block.id ? { ...b, backendId: dtoId } as Block : b))
              );
            }
          } else if (block.backendId) {
            // Block exists on backend but user removed the image — update content only
            const dto = await blockService.updateBlock(targetPageId, block.backendId, {
              content: imageContent,
              order_index: i,
            });
            syncedBackendIds.push(dto.id);
          }
          // If no mediaId and no backendId, skip entirely (unconfigured image block
          // that slipped through — shouldn't happen after filter above)
        } else {
          // Video block — only reaches here if URL is non-empty (filtered above)
          const dto = block.backendId
            ? await blockService.updateBlock(targetPageId, block.backendId, {
                content: block.url,
                order_index: i,
              })
            : await blockService.createBlock(targetPageId, {
                type: 'video',
                content: block.url,
                order_index: i,
              });

          syncedBackendIds.push(dto.id);

          if (!block.backendId || block.backendId !== dto.id) {
            const dtoId = dto.id;
            setBlocks((prev) =>
              prev.map((b) => (b.id === block.id ? { ...b, backendId: dtoId } as Block : b))
            );
          }
        }
      } catch (blockErr: unknown) {
        // PB-03: Record failure but continue syncing remaining blocks
        hasPartialFailure = true;
        failedBlockLabels.push(`${block.label} (#${i + 1})`);
        console.error(`[syncToBackend] Failed to sync block "${block.label}" (index ${i}):`, blockErr);

        // If this block already had a backendId, include it in ordering
        if (block.backendId) {
          syncedBackendIds.push(block.backendId);
        }
      }
    }

    if (syncedBackendIds.length > 0) {
      await blockService.reorderBlocks(targetPageId, syncedBackendIds);
    }

    initialBackendBlockIdsRef.current = syncedBackendIds;

    // PB-03: If there were partial failures, throw so caller shows appropriate message
    if (hasPartialFailure) {
      throw new Error(
        `Một số khối nội dung không thể lưu: ${failedBlockLabels.join(', ')}. Các khối còn lại đã được lưu thành công. Vui lòng thử lại.`
      );
    }

    return { pageId: targetPageId, slug: savedSlug };
  }, [activeSite?.id, blocks, currentPageId, description, setSearchParams, slug, title]);

  /**
   * PB-01: Validate blocks before submit.
   * - Video Blocks with empty URL are SKIPPED (they will be filtered out before sync).
   * - Video Blocks with non-empty but INVALID URLs are rejected with clear error.
   * - For publish: Image Blocks without media are rejected.
   */
  const validateBlocksBeforeSubmit = useCallback((mode: 'save' | 'publish' = 'save'): boolean => {
    // Check video blocks: only reject if URL is non-empty but invalid
    const invalidVideo = blocks.find(
      (b) => b.type === 'video' && b.url.trim() !== '' && !isValidVideoUrl(b.url)
    );
    if (invalidVideo) {
      setSelectedId(invalidVideo.id);
      const el = document.querySelector(`[data-block-id="${invalidVideo.id}"]`);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      notify('URL video không hợp lệ. Vui lòng nhập link YouTube, Vimeo hoặc file video (.mp4, .webm, .ogg).', 'error');
      return false;
    }

    // PB-02: On publish, reject unconfigured Image Blocks (no image selected)
    if (mode === 'publish') {
      const unconfiguredImage = blocks.find(
        (b) => b.type === 'image' && !b.mediaId && !b.src.trim()
      );
      if (unconfiguredImage) {
        setSelectedId(unconfiguredImage.id);
        const el = document.querySelector(`[data-block-id="${unconfiguredImage.id}"]`);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        notify('Vui lòng chọn ảnh cho Image Block trước khi xuất bản, hoặc xóa Block này.', 'error');
        return false;
      }
    }

    return true;
  }, [blocks]);

  const save = useCallback(async (): Promise<void> => {
    if (!validateBlocksBeforeSubmit('save')) return;

    const timestamp = new Date().toLocaleTimeString('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      day: '2-digit',
      month: '2-digit',
    });

    try {
      await syncToBackend();
      const draftData: PageDraft = {
        blocks,
        title,
        slug,
        description,
        updatedAt: timestamp,
        status: draftStatus,
      };
      localStorage.setItem(storageKey, JSON.stringify(draftData));
      setLastSaved(timestamp);
      notify('Đã lưu trang và khối nội dung lên máy chủ');
    } catch (err: unknown) {
      const msg = extractApiErrorMessage(err, 'Không thể lưu lên máy chủ.');
      notify(`Lỗi khi lưu: ${msg}`, 'error');
    }
  }, [blocks, description, draftStatus, slug, storageKey, syncToBackend, title, validateBlocksBeforeSubmit]);

  const publish = async (): Promise<void> => {
    if (!validateBlocksBeforeSubmit('publish')) return;

    const timestamp = new Date().toLocaleTimeString('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      day: '2-digit',
      month: '2-digit',
    });

    try {
      const synced = await syncToBackend();
      const published = await pageService.publishPage(synced.pageId);
      const publishedSlug = (published.slug || synced.slug || '').replace(/^\/+/, '');

      setDraftStatus('published');
      if (publishedSlug) {
        setSlug(publishedSlug);
        setSearchParams({ id: String(synced.pageId), slug: publishedSlug }, { replace: true });
      }
      setLastSaved(timestamp);

      const draftData: PageDraft = {
        blocks,
        title,
        slug: publishedSlug || slug,
        description,
        updatedAt: timestamp,
        status: 'published',
      };
      localStorage.setItem(storageKey, JSON.stringify(draftData));

      notify('Đã xuất bản trang thành công');
    } catch (err: unknown) {
      const msg = extractApiErrorMessage(err, 'Không thể xuất bản trang lên máy chủ.');
      notify(`Lỗi khi xuất bản: ${msg}`, 'error');
    }
  };

  // Đóng modal khi bấm Escape
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (preview) setPreview(false);
        if (settingsOpen) setSettingsOpen(false);
        if (sidebarOpen) setSidebarOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [preview, settingsOpen, sidebarOpen]);

  return (
    <div className="app-shell">
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="main-area">
        <Topbar
          title={title}
          status={draftStatus}
          onMenu={() => setSidebarOpen(true)}
          onPreview={() => setPreview(true)}
          onSave={save}
          onPublish={publish}
          onSettings={() => setSettingsOpen((value) => !value)}
        />

        <div className="workspace">
          <div className="editor-toolbar">
            <div className="toolbar-left">
              <span className="toolbar-label">Thêm khối:</span>
              <span className="toolbar-divider" />

              <button
                type="button"
                className="tool-tab"
                onClick={() => addBlock('text')}
              >
                T · Văn bản
              </button>

              <button
                type="button"
                className="tool-tab"
                onClick={() => addBlock('image')}
              >
                ▧ Tải lên ảnh
              </button>

              <button
                type="button"
                className="tool-tab"
                onClick={() => addBlock('video')}
              >
                ▣ Nội dung Video
              </button>
            </div>

            <div className="toolbar-right">
              
              <button
                type="button"
                className="mobile-settings-link"
                onClick={() => setSettingsOpen((value) => !value)}
              >
                Cài đặt
              </button>
            </div>
          </div>

          <div className="editor-layout">
            <BlockEditor
              blocks={blocks}
              onUpdate={updateBlock}
              onDelete={deleteBlock}
              onMove={moveBlock}
              onDuplicate={duplicateBlock}
              onAdd={addBlock}
              selectedId={selectedId}
              setSelectedId={setSelectedId}
            />

            <SettingsPanel
              title={title}
              setTitle={setTitle}
              slug={slug}
              setSlug={setSlug}
              description={description}
              setDescription={setDescription}
              visible={settingsOpen}
              onClose={() => setSettingsOpen(false)}
              lastSaved={lastSaved}
              status={draftStatus}
            />
          </div>
        </div>
      </div>

      {toast && (
        <div
          className="toast"
          role={toastType === 'error' ? 'alert' : 'status'}
          data-testid={toastType === 'error' ? 'page-builder-error-toast' : undefined}
          style={
            toastType === 'error'
              ? {
                  background: 'var(--status-danger-bg)',
                  color: 'var(--status-danger-text)',
                  border: '1px solid var(--status-danger-text)',
                  fontWeight: 600,
                }
              : undefined
          }
        >
          {toastType === 'error' ? <AlertTriangle size={16} /> : <Check size={16} />}
          {toast}
        </div>
      )}

      {preview && (
        <div
          className="preview-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setPreview(false);
            }
          }}
        >
          <div className={`preview-modal ${previewSize}`}>
            <div className="preview-modal-header">
              <div>
                <strong>Xem trước trang</strong>
                <span>Kiểm tra giao diện trên các thiết bị trước khi xuất bản</span>
              </div>

              <div className="preview-device-controls">
                <button
                  type="button"
                  className={previewSize === 'desktop' ? 'active' : ''}
                  onClick={() => setPreviewSize('desktop')}
                  title="Xem trên máy tính"
                  aria-label="Xem trên máy tính"
                >
                  <Monitor size={17} />
                </button>

                <button
                  type="button"
                  className={previewSize === 'tablet' ? 'active' : ''}
                  onClick={() => setPreviewSize('tablet')}
                  title="Xem trên máy tính bảng"
                  aria-label="Xem trên máy tính bảng"
                >
                  <Tablet size={17} />
                </button>

                <button
                  type="button"
                  className={previewSize === 'mobile' ? 'active' : ''}
                  onClick={() => setPreviewSize('mobile')}
                  title="Xem trên điện thoại"
                  aria-label="Xem trên điện thoại"
                >
                  <Smartphone size={17} />
                </button>

                <button
                  type="button"
                  className="close-preview"
                  onClick={() => setPreview(false)}
                  title="Đóng xem trước"
                  aria-label="Đóng xem trước"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            <div className="preview-viewport">
              <article className="preview-page">
                <div className="preview-site-nav">
                  <b>
                    CMS<span>Builder</span>
                  </b>

                  <span>Trang chủ　 Giới thiệu　 Sản phẩm　 Liên hệ</span>
                </div>

                {blocks.length === 0 ? (
                  <div style={{ textAlign: 'center', padding: '40px 0', color: 'var(--text-muted)' }}>
                    Chưa có khối nội dung nào trong bản xem trước.
                  </div>
                ) : (
                  blocks.map((block) => (
                    <div className="preview-content" key={block.id}>
                      {block.type === 'text' ? (
                        <>
                          {block.level === 'h1' && <h1>{block.content}</h1>}
                          {block.level === 'h2' && <h2>{block.content}</h2>}
                          {block.level === 'h3' && <h3>{block.content}</h3>}
                          {block.level === 'p' && (
                            <p style={{ fontWeight: 600, fontSize: '16px' }}>
                              {block.content}
                            </p>
                          )}
                          <p>{block.body}</p>
                        </>
                      ) : block.type === 'image' ? (
                        <>
                          {block.src && (
                            <img
                              src={block.src}
                              alt={block.alt || 'Hình ảnh'}
                            />
                          )}
                          {block.caption && <small>{block.caption}</small>}
                        </>
                      ) : (
                        <div className="preview-video" style={{ padding: 0 }}>
                          {extractYouTubeId(block.url) ? (
                            <iframe
                              title={block.title || 'YouTube video'}
                              src={`https://www.youtube-nocookie.com/embed/${extractYouTubeId(
                                block.url
                              )}`}
                              style={{
                                width: '100%',
                                height: '100%',
                                border: 0,
                                minHeight: '270px',
                              }}
                              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                              allowFullScreen
                            />
                          ) : (
                            <div
                              style={{
                                display: 'grid',
                                placeContent: 'center',
                                justifyItems: 'center',
                                height: '100%',
                                minHeight: '200px',
                              }}
                            >
                              <div className="play-button">▶</div>
                              <p style={{ marginTop: 8 }}>{block.title || 'Video'}</p>
                              {block.url && (
                                <small style={{ color: 'var(--text-muted)' }}>
                                  {block.url}
                                </small>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))
                )}

                <footer>© 2026 CMSBuilder. All rights reserved.</footer>
              </article>
            </div>

            <div className="preview-footer">
              <span>
                <ExternalLink size={14} />
                {draftStatus === 'published' ? 'Đã xuất bản' : 'Bản xem trước · Chưa công khai'}
              </span>

              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                {slug && (
                  <a
                    href={`/p/${slug.replace(/^\/+/, '')}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.375rem',
                      padding: '0.5rem 0.875rem',
                      borderRadius: '0.5rem',
                      border: '1px solid var(--border-strong, #CBD5E1)',
                      color: 'var(--text-primary, #0F172A)',
                      textDecoration: 'none',
                      fontSize: '0.8125rem',
                      fontWeight: 600,
                      minHeight: '2.75rem',
                      boxSizing: 'border-box',
                    }}
                  >
                    <ExternalLink size={14} />
                    Mở trang công khai
                  </a>
                )}

                <button
                  type="button"
                  className="primary-btn"
                  onClick={() => {
                    setPreview(false);
                    publish();
                  }}
                >
                  Xuất bản trang
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
