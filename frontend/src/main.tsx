import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { BrandProvider } from "./brand/BrandContext";
import { AppShell } from "./components/AppShell";
import { ToastProvider } from "./components/Toasts";
import { BrandPage } from "./pages/BrandPage";
import { IconsPage } from "./pages/IconsPage";
import { LoginPage } from "./pages/LoginPage";
import { PresentationsPage } from "./pages/PresentationsPage";
import { TemplatesPage } from "./pages/TemplatesPage";
import "./styles/app.css";

// El editor (Konva) se descarga solo al abrir una presentación.
const StudioPage = lazy(() => import("./pages/StudioPage").then((m) => ({ default: m.StudioPage })));

function Root() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <LoginPage />;
  return (
    <BrandProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<PresentationsPage />} />
          <Route path="p/:id" element={<Suspense fallback={<div className="page"><p className="eyebrow">Cargando editor…</p></div>}><StudioPage /></Suspense>} />
          <Route path="biblioteca/plantillas" element={<TemplatesPage />} />
          <Route path="biblioteca/iconos" element={<IconsPage />} />
          <Route path="biblioteca/marca" element={<BrandPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrandProvider>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Root />
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  </StrictMode>,
);
