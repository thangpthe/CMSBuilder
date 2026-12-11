import AdminLayout from '../../components/layout/AdminLayout';
import { SitesManagementView } from '../../features/sites/SitesManagementView';

export default function SitesPage() {
  return (
    <AdminLayout breadcrumbLabel="Quản lý Website">
      <SitesManagementView />
    </AdminLayout>
  );
}
