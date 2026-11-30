import { useCallback, useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import {
  fetchFarms,
  fetchHealth,
  getApiErrorMessage,
} from '../../services/api.js'
import Sidebar from './Sidebar.jsx'
import Topbar from './Topbar.jsx'

const pageTitles = {
  '/app': 'Overview',
  '/app/farms': 'Farms',
  '/app/crops': 'Crops',
  '/app/sensors': 'Sensors',
  '/app/disease-detection': 'Disease Detection',
  '/app/risk-prediction': 'Risk Prediction',
  '/app/sensor-fusion': 'Sensor Fusion',
  '/app/alerts': 'Alerts',
  '/app/recommendations': 'Recommendations',
  '/app/analytics': 'Analytics',
}

export default function AppLayout() {
  const location = useLocation()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)
  const [health, setHealth] = useState({ status: 'loading', data: null, error: '' })
  const [farms, setFarms] = useState([])
  const [farmsStatus, setFarmsStatus] = useState('loading')
  const [farmsError, setFarmsError] = useState('')
  const [selectedFarmId, setSelectedFarmId] = useState('')

  const checkHealth = useCallback(async () => {
    setHealth({ status: 'loading', data: null, error: '' })
    try {
      const data = await fetchHealth()
      if (data.status !== 'ok' || data.database !== 'connected') {
        throw new Error('The backend health response did not confirm database connectivity.')
      }
      setHealth({ status: 'connected', data, error: '' })
    } catch (error) {
      setHealth({ status: 'error', data: null, error: getApiErrorMessage(error) })
    }
  }, [])

  const refreshFarms = useCallback(async () => {
    setFarmsStatus('loading')
    setFarmsError('')
    try {
      const data = await fetchFarms()
      setFarms(data)
      setSelectedFarmId((current) =>
        data.some((farm) => farm.id === current) ? current : data[0]?.id ?? '',
      )
      setFarmsStatus('success')
      return true
    } catch (error) {
      setFarmsError(getApiErrorMessage(error))
      setFarmsStatus('error')
      return false
    }
  }, [])

  useEffect(() => {
    checkHealth()
  }, [checkHealth])

  useEffect(() => {
    refreshFarms()
  }, [refreshFarms])

  useEffect(() => {
    setMobileSidebarOpen(false)
  }, [location.pathname])

  const title = pageTitles[location.pathname] ?? 'Overview'

  return (
    <div className="min-h-screen bg-cream text-forest-950">
      <div className="flex min-h-screen">
        <Sidebar
          collapsed={sidebarCollapsed}
          mobileOpen={mobileSidebarOpen}
          onToggle={() => setSidebarCollapsed((value) => !value)}
          onClose={() => setMobileSidebarOpen(false)}
        />
        <div className="min-w-0 flex-1">
          <Topbar
            title={title}
            health={health}
            onRetry={checkHealth}
            onMenu={() => setMobileSidebarOpen(true)}
            mobileMenuOpen={mobileSidebarOpen}
            farms={farms}
            farmsStatus={farmsStatus}
            selectedFarmId={selectedFarmId}
            onSelectFarm={setSelectedFarmId}
          />
            <main className="mx-auto w-full max-w-[1600px] px-4 py-5 sm:px-6 sm:py-7 lg:px-8 lg:py-8">
            <Outlet
              context={{
                health,
                onRetryHealth: checkHealth,
                farms,
                farmsStatus,
                farmsError,
                selectedFarmId,
                onRefreshFarms: refreshFarms,
              }}
            />
          </main>
        </div>
      </div>
    </div>
  )
}
