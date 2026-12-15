import { BrowserRouter, Navigate, Route, Routes } from "react-router"
import { AppLayout } from "../layouts/AppLayout"
import { CrmLayout } from "../pages/CRM/CrmLayout"
import { EnquiriesPage } from "../pages/CRM/EnquiriesPage"
import { PipelinePage } from "../pages/CRM/PipelinePage"
import { NotFoundPage } from "../pages/NotFoundPage"
import { OverviewPage } from "../pages/OverviewPage"
import { SectionPendingPage } from "../pages/SectionPendingPage"
import { SimulationPage } from "../pages/Simulation/SimulationPage"
import { ExpensesPage } from "../pages/Setup/ExpensesPage"
import { ReviewPage } from "../pages/Setup/ReviewPage"
import { SetupHomePage } from "../pages/Setup/SetupHomePage"
import { SetupLayout } from "../pages/Setup/SetupLayout"

export function AppRoutes() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<OverviewPage />} />
          <Route path="billing" element={<SectionPendingPage title="Billing & Clienteling" />} />
          <Route path="complaints" element={<SectionPendingPage title="Complaints" />} />
          <Route path="products" element={<SectionPendingPage title="Products, Price & Schemes" />} />
          <Route path="inward" element={<SectionPendingPage title="Inward & Invoices" />} />
          <Route path="analytics" element={<SectionPendingPage title="Analytics" />} />
          <Route path="accounts" element={<SectionPendingPage title="Accounts & GST" />} />
          <Route path="setup" element={<SetupLayout />}>
            <Route index element={<SetupHomePage />} />
            <Route path="expenses" element={<ExpensesPage />} />
            <Route path="review" element={<ReviewPage />} />
          </Route>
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
