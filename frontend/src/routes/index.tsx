import { BrowserRouter, Navigate, Route, Routes } from "react-router"
import { AuthProvider } from "../auth/AuthContext"
import { DemoAuthScreen } from "../auth/DemoAuthScreen"
import { RequireAuth } from "../auth/RequireAuth"
import { AppLayout } from "../layouts/AppLayout"
import { ChangePasswordPage } from "../pages/Auth/ChangePasswordPage"
import { LoginPage } from "../pages/Auth/LoginPage"
import { CrmLayout } from "../pages/CRM/CrmLayout"
import { EnquiriesPage } from "../pages/CRM/EnquiriesPage"
import { PipelinePage } from "../pages/CRM/PipelinePage"
import { ForbiddenPage } from "../pages/ForbiddenPage"
import { NotFoundPage } from "../pages/NotFoundPage"
import { OverviewPage } from "../pages/OverviewPage"
import { ProductsPage } from "../pages/Products/ProductsPage"
import { InwardPage } from "../pages/Inward/InwardPage"
import { BillingPage } from "../pages/Billing/BillingPage"
import { ComplaintsPage } from "../pages/Complaints/ComplaintsPage"
import { AnalyticsPage } from "../pages/Analytics/AnalyticsPage"
import { SectionPendingPage } from "../pages/SectionPendingPage"
import { SimulationPage } from "../pages/Simulation/SimulationPage"
import { SettingsPage } from "../pages/Settings/SettingsPage"
import { ExpensesPage } from "../pages/Setup/ExpensesPage"
import { ReviewPage } from "../pages/Setup/ReviewPage"
import { SetupHomePage } from "../pages/Setup/SetupHomePage"
import { SetupLayout } from "../pages/Setup/SetupLayout"

export function AppRoutes() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route
            path="/login"
            element={
              <DemoAuthScreen>
                <LoginPage />
              </DemoAuthScreen>
            }
          />
          <Route
            path="/change-password"
            element={
              <DemoAuthScreen>
                <ChangePasswordPage />
              </DemoAuthScreen>
            }
          />
          <Route element={<AppLayout />}>
            <Route index element={<OverviewPage />} />
            <Route element={<RequireAuth />}>
              <Route path="billing" element={<BillingPage />} />
              <Route path="complaints" element={<ComplaintsPage />} />
              <Route path="products" element={<ProductsPage />} />
              <Route path="inward" element={<InwardPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="accounts" element={<SectionPendingPage title="Accounts & GST" />} />
              <Route path="settings" element={<SettingsPage />} />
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
              <Route path="forbidden" element={<ForbiddenPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
