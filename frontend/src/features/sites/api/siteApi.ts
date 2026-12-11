import { ApiError } from '../../pages/types/page.types';
import { readEnv } from '../../pages/api/pageApi.real';
import type {
  CreateSiteRequest,
  Site,
  SiteListResult,
  SiteStatus,
  UpdateSiteRequest,
} from '../types/site.types';

const API_BASE_URL = (
  readEnv('API_URL') ||
  readEnv('API_BASE_URL') ||
  'http://127.0.0.1:8000'
).replace(/\/$/, '');

interface BackendSite {
  id: number | string;
  owner_id: number | string;
  name: string;
  slug: string;
  domain: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

interface BackendSiteListResponse {
  items: BackendSite[];
  total: number;
  skip: number;
  limit: number;
}

function mapSite(bs: BackendSite): Site {
  const status: SiteStatus =
    bs.status === 'suspended' || bs.status === 'archived' ? bs.status : 'active';
  return {
    id: String(bs.id),
    ownerId: String(bs.owner_id),
    name: bs.name,
    slug: bs.slug,
    domain: bs.domain ?? null,
    status,
    createdAt: bs.created_at,
    updatedAt: bs.updated_at,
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
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        ...headers,
        ...(init?.headers as Record<string, string> | undefined),
      },
    });
  } catch {
    throw new ApiError('Không thể kết nối tới máy chủ.', 0);
  }

  if (res.status === 401) {
    if (typeof window !== 'undefined') {
      window.localStorage.removeItem('access_token');
      if (!window.location.pathname.includes('/login')) {
        window.location.href = '/login';
      }
    }
    throw new ApiError('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 401);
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

export const siteApi = {
  async getSites(skip = 0, limit = 100): Promise<SiteListResult> {
    const res = await request<BackendSiteListResponse>(`/api/sites?skip=${skip}&limit=${limit}`);
    return {
      items: (res.items ?? []).map(mapSite),
      total: res.total ?? 0,
    };
  },

  async createSite(payload: CreateSiteRequest): Promise<Site> {
    const body = await request<BackendSite>('/api/sites', {
      method: 'POST',
      body: JSON.stringify({
        name: payload.name.trim(),
        ...(payload.slug?.trim() ? { slug: payload.slug.trim() } : {}),
        ...(payload.domain?.trim() ? { domain: payload.domain.trim() } : {}),
      }),
    });
    return mapSite(body);
  },

  async updateSite(siteId: string, payload: UpdateSiteRequest): Promise<Site> {
    const body = await request<BackendSite>(`/api/sites/${encodeURIComponent(siteId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    return mapSite(body);
  },

  async deleteSite(siteId: string): Promise<{ success: boolean; message: string }> {
    const res = await request<{ success?: boolean; message?: string }>(
      `/api/sites/${encodeURIComponent(siteId)}`,
      { method: 'DELETE' }
    );
    return {
      success: res?.success ?? true,
      message: res?.message || 'Đã xóa Website thành công.',
    };
  },
};
