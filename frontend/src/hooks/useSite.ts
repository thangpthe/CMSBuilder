import { useContext } from 'react';
import { SiteContext, type SiteContextValue } from '../contexts/SiteContext';

export function useSite(): SiteContextValue {
  const ctx = useContext(SiteContext);
  if (!ctx) {
    throw new Error('useSite must be used inside SiteProvider');
  }
  return ctx;
}
