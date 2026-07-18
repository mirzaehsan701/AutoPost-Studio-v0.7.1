import { Navigate, Route, Routes } from "react-router-dom";

import { DashboardLayout } from "./layouts/dashboard-layout";
import { DashboardPage } from "./pages/dashboard";
import { AiCaptionsPage } from "./pages/ai-captions";
import { FacebookPagesPage } from "./pages/facebook-pages";
import { MediaFoldersPage } from "./pages/media-folders";
import { SchedulePage } from "./pages/schedule";
import { HistoryPage } from "./pages/history";
import { SectionPage } from "./pages/section-page";
import { SettingsPage } from "./pages/settings";

export default function App() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="pages" element={<FacebookPagesPage />} />
        <Route path="media" element={<MediaFoldersPage />} />
        <Route path="captions" element={<AiCaptionsPage />} />
        <Route path="schedule" element={<SchedulePage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="logs" element={<SectionPage section="logs" />} />
        <Route path="*" element={<Navigate replace to="/" />} />
      </Route>
    </Routes>
  );
}
