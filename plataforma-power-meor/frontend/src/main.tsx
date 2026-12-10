import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useParams, useSearchParams } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { BrandProvider } from "./brand/BrandContext";
import { AppShell } from "./components/AppShell";
import { ToastProvider } from "./components/Toasts";
import { BrandPage } from "./pages/BrandPage";
import { IconsPage } from "./pages/IconsPage";
import { LoginPage } from "./pages/LoginPage";
import { HomePage } from "./pages/HomePage";
import { PendingPage } from "./pages/PendingPage";
import { BoardPage } from "./pages/BoardPage";
import { PresentationsPage } from "./pages/PresentationsPage";
import { TemplatesPage } from "./pages/TemplatesPage";
import "./styles/app.css";

// El editor (Konva) se descarga solo al abrir una presentación.
const StudioPage = lazy(() => import("./pages/StudioPage").then((m) => ({ default: m.StudioPage })));

/** Un editor nuevo por presentación y lámina de entrada: al pasar de una a otra (por
    ejemplo, desde un aviso) el anterior guarda lo pendiente con su propio id y el nuevo
    lee la lámina y el panel del enlace. */
function StudioKeyed() {
  const { id } = useParams<{ id: string }>();
  const [search] = useSearchParams();
  return <StudioPage key={`${id}:${search.get("l") ?? ""}:${search.get("panel") ?? ""}`} />;
}

function Root() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <LoginPage />;
  return (
    <BrandProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<HomePage />} />
          <Route path="pendientes" element={<PendingPage />} />
          <Route path="p/:id/tablero" element={<BoardPage />} />
          <Route path="presentaciones" element={<PresentationsPage />} />
          <Route path="p/:id" element={<Suspense fallback={<div className="loading-screen"><span className="loader" /><p>Preparando el estudio…</p></div>}><StudioKeyed /></Suspense>} />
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
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <ToastProvider>
        <AuthProvider>
          <Root />
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  </StrictMode>,
);
