import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './components/auth/AuthProvider.jsx'
import AppLayout from './components/app/AppLayout.jsx'
import LandingPage from './pages/LandingPage.jsx'

const DashboardPage = lazy(() => import('./pages/DashboardPage.jsx'))
const DiseaseDetectionPage = lazy(() => import('./pages/DiseaseDetectionPage.jsx'))
const CropMonitoringPage = lazy(() => import('./pages/CropMonitoringPage.jsx'))
const ResourcePage = lazy(() => import('./pages/ResourcePage.jsx'))
const RegisterPage = lazy(() => import('./pages/RegisterPage.jsx'))
const FarmsPage = lazy(() => import('./pages/FarmsPage.jsx'))

function AppLoading() {
  return (
    <main className="grid min-h-screen place-items-center bg-cream px-5 text-sm font-semibold text-forest-700">
      Loading EdgeCrop workspace…
    </main>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Suspense fallback={<AppLoading />}>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/dashboard" element={<Navigate to="/app" replace />} />
          <Route path="/app" element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="farms" element={<FarmsPage />} />
            <Route path="crops" element={<CropMonitoringPage />} />
            <Route path="sensors" element={<ResourcePage resource="sensors" />} />
            <Route path="disease-detection" element={<DiseaseDetectionPage />} />
            <Route path="risk-prediction" element={<ResourcePage resource="risk" />} />
            <Route path="sensor-fusion" element={<ResourcePage resource="fusion" />} />
            <Route path="alerts" element={<ResourcePage resource="alerts" />} />
            <Route path="recommendations" element={<ResourcePage resource="recommendations" />} />
            <Route path="analytics" element={<ResourcePage resource="analytics" />} />
            <Route path="*" element={<Navigate to="/app" replace />} />
          </Route>
          <Route path="*" element={<LandingPage />} />
        </Routes>
      </Suspense>
    </AuthProvider>
  )
}
