export type SiteStatus = 'active' | 'suspended' | 'archived';

export interface Site {
  id: string;
  ownerId: string;
  name: string;
  slug: string;
  domain: string | null;
  status: SiteStatus;
  createdAt: string;
  updatedAt: string;
}

export interface CreateSiteRequest {
  name: string;
  slug?: string;
  domain?: string | null;
}

export interface UpdateSiteRequest {
  name?: string;
  slug?: string;
  domain?: string | null;
  status?: SiteStatus;
}

export interface SiteListResult {
  items: Site[];
  total: number;
}
