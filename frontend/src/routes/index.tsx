import { BrowserRouter, Navigate, Route, Routes } from "react-router"
import { AppLayout } from "../layouts/AppLayout"
import { CrmLayout } from "../pages/CRM/CrmLayout"
import { EnquiriesPage } from "../pages/CRM/EnquiriesPage"
import { PipelinePage } from "../pages/CRM/PipelinePage"
import { NotFoundPage } from "../pages/NotFoundPage"
import { OverviewPage } from "../pages/OverviewPage"
import { SimulationPage } from "../pages/Simulation/SimulationPage"

export function AppRoutes() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<OverviewPage />} />
          <Route path="crm" element={<CrmLayout />}>
            <Route index element={<Navigate to="enquiries" replace />} />
            <Route path="enquiries" element={<EnquiriesPage />} />
            <Route path="pipeline" element={<PipelinePage />} />
          </Route>
          <Route path="simulation" element={<SimulationPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
