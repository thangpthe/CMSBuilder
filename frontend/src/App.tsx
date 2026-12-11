import { AuthProvider } from "./contexts/AuthContext";
import { SiteProvider } from "./contexts/SiteContext";
import AppRoutes from "./routes/AppRoutes";
import "./App.css";

function App() {
  return (
    <AuthProvider>
      <SiteProvider>
        <AppRoutes />
      </SiteProvider>
    </AuthProvider>
  );
}

export default App;
