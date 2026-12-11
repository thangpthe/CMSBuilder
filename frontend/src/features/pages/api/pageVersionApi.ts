import { ApiError, type Page } from '../types/page.types';
import { readEnv } from './pageApi.real';

const API_BASE_URL = (
  readEnv('API_URL') ||
  readEnv('API_BASE_URL') ||
  'http://127.0.0.1:8000'
).replace(/\/$/, '');

export interface PageVersionBlockSnapshot {
  id?: number;
  type: string;
  content: string | null;
  media_id: number | null;
  order_index: number;
}

export interface PageVersionSnapshot {
  title: string;
  description: string | null;
  slug: string | null;
  status: string;
  blocks: PageVersionBlockSnapshot[];
}

export interface PageVersion {
  id: string;
  pageId: string;
  siteId: string;
  versionNumber: number;
  title: string;
  description: string | null;
  slug: string | null;
  status: 'draft' | 'published';
  snapshot: PageVersionSnapshot;
  createdBy: string | null;
  restoreOfVersionId: string | null;
  createdAt: string;
}

interface BackendPageVersion {
  id: number;
  page_id: number;
  site_id: number;
  version_number: number;
  title: string;
  description: string | null;
  slug: string | null;
  status: string;
  snapshot: PageVersionSnapshot;
  created_by: number | null;
  restore_of_version_id: number | null;
  created_at: string;
}

function mapVersion(bv: BackendPageVersion): PageVersion {
  return {
    id: String(bv.id),
    pageId: String(bv.page_id),
    siteId: String(bv.site_id),
    versionNumber: bv.version_number,
    title: bv.title,
    description: bv.description ?? null,
    slug: bv.slug ?? null,
    status: bv.status === 'published' ? 'published' : 'draft',
    snapshot: bv.snapshot ?? {
      title: bv.title,
      description: bv.description,
      slug: bv.slug,
      status: bv.status,
      blocks: [],
    },
    createdBy: bv.created_by != null ? String(bv.created_by) : null,
    restoreOfVersionId:
      bv.restore_of_version_id != null ? String(bv.restore_of_version_id) : null,
    createdAt: bv.created_at,
  };
}

function getAuthToken(): string | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage.getItem('access_token') : null;
  } catch {
    return null;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { ...headers, ...(init?.headers as Record<string, string> | undefined) },
    });
  } catch {
    throw new ApiError('Không thể kết nối tới máy chủ.', 0);
  }

  if (res.status === 401) {
    if (typeof window !== 'undefined') {
      window.localStorage.removeItem('access_token');
      if (!window.location.pathname.includes('/login')) window.location.href = '/login';
    }
    throw new ApiError('Phiên đăng nhập đã hết hạn.', 401);
  }

  let body: any = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }

  if (!res.ok) {
    const message = (body && (body.detail || body.message)) || `Yêu cầu thất bại (${res.status}).`;
    throw new ApiError(typeof message === 'string' ? message : JSON.stringify(message), res.status);
  }

  return body as T;
}

interface BackendPage {
  id: number | string;
  site_id?: number;
  owner_id?: number;
  title: string;
  description?: string | null;
  slug?: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

function mapRestoredPage(bp: BackendPage): Page {
  return {
    id: String(bp.id),
    siteId: bp.site_id != null ? String(bp.site_id) : undefined,
    title: bp.title,
    slug: bp.slug ?? '',
    description: bp.description ?? '',
    status: bp.status === 'published' ? 'published' : 'draft',
    author: {
      id: bp.owner_id != null ? String(bp.owner_id) : 'owner',
      name: bp.owner_id != null ? `User #${bp.owner_id}` : 'Admin',
    },
    createdAt: bp.created_at,
    updatedAt: bp.updated_at,
  };
}

export const pageVersionApi = {
  async getVersions(pageId: string): Promise<PageVersion[]> {
    const res = await request<{ items: BackendPageVersion[]; total: number }>(
      `/api/pages/${encodeURIComponent(pageId)}/versions`
    );
    return (res.items ?? []).map(mapVersion);
  },

  async restoreVersion(pageId: string, versionId: string): Promise<Page> {
    const res = await request<BackendPage>(
      `/api/pages/${encodeURIComponent(pageId)}/versions/${encodeURIComponent(versionId)}/restore`,
      { method: 'POST' }
    );
    return mapRestoredPage(res);
  },
};
