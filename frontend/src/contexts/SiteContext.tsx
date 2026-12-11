import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { useAuth } from '../hooks/useAuth';
import { siteApi } from '../features/sites/api/siteApi';
import type { Site } from '../features/sites/types/site.types';

const ACTIVE_SITE_STORAGE_KEY = 'cms_active_site_id';

export interface SiteContextValue {
  sites: Site[];
  activeSite: Site | null;
  activeSiteId: string | null;
  loading: boolean;
  error: string | null;
  setActiveSiteId: (siteId: string) => void;
  refreshSites: () => Promise<Site[]>;
}

export const SiteContext = createContext<SiteContextValue | undefined>(undefined);

function readStoredSiteId(): string | null {
  try {
    return typeof window !== 'undefined'
      ? window.localStorage.getItem(ACTIVE_SITE_STORAGE_KEY)
      : null;
  } catch {
    return null;
  }
}

function writeStoredSiteId(siteId: string | null): void {
  try {
    if (typeof window === 'undefined') return;
    if (siteId) window.localStorage.setItem(ACTIVE_SITE_STORAGE_KEY, siteId);
    else window.localStorage.removeItem(ACTIVE_SITE_STORAGE_KEY);
  } catch {
    /* ignore storage errors */
  }
}

export function SiteProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated, user } = useAuth();
  const [sites, setSites] = useState<Site[]>([]);
  const [activeSiteId, setActiveSiteIdState] = useState<string | null>(() => readStoredSiteId());
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const refreshSites = useCallback(async (): Promise<Site[]> => {
    if (!isAuthenticated) {
      setSites([]);
      setActiveSiteIdState(null);
      return [];
    }
    setLoading(true);
    setError(null);
    try {
      const res = await siteApi.getSites(0, 100);
      setSites(res.items);
      setActiveSiteIdState((prev) => {
        const current = prev || readStoredSiteId();
        if (current && res.items.some((s) => s.id === current)) {
          writeStoredSiteId(current);
          return current;
        }
        const preferred =
          res.items.find((s) => s.status === 'active') || res.items[0] || null;
        const nextId = preferred ? preferred.id : null;
        writeStoredSiteId(nextId);
        return nextId;
      });
      return res.items;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải danh sách Website.');
      return [];
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated) {
      refreshSites();
    } else {
      setSites([]);
      setActiveSiteIdState(null);
      writeStoredSiteId(null);
    }
  }, [isAuthenticated, user?.id, refreshSites]);

  const setActiveSiteId = useCallback((siteId: string) => {
    setActiveSiteIdState(siteId);
    writeStoredSiteId(siteId);
  }, []);

  const activeSite = useMemo(
    () => sites.find((s) => s.id === activeSiteId) ?? sites[0] ?? null,
    [sites, activeSiteId]
  );

  const value = useMemo<SiteContextValue>(
    () => ({
      sites,
      activeSite,
      activeSiteId: activeSite?.id ?? null,
      loading,
      error,
      setActiveSiteId,
      refreshSites,
    }),
    [sites, activeSite, loading, error, setActiveSiteId, refreshSites]
  );

  return <SiteContext.Provider value={value}>{children}</SiteContext.Provider>;
}
