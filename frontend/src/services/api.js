import axios from 'axios'

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
  timeout: 8000,
  headers: {
    Accept: 'application/json',
  },
})

const TOKEN_KEY = 'edgecrop_access_token'

apiClient.interceptors.request.use((config) => {
  const token = sessionStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url ?? ''
    const isPublicAuthRequest = url === '/auth/login' || url === '/auth/register'
    if (error.response?.status === 401 && !isPublicAuthRequest) {
      clearAccessToken()
    }
    return Promise.reject(error)
  },
)

export async function fetchHealth() {
  const { data } = await apiClient.get('/health')
  return data
}

export async function fetchDiseaseDetectionStatus() {
  const { data } = await apiClient.get('/disease-detections/status')
  return data
}

export async function registerAccount(credentials) {
  const { data } = await apiClient.post('/auth/register', credentials)
  return data
}

export async function loginAccount(credentials) {
  const { data } = await apiClient.post('/auth/login', credentials)
  return data
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get('/auth/me')
  return data
}

export async function fetchFarms() {
  const { data } = await apiClient.get('/farms')
  return data
}

export async function createFarm(farm) {
  const { data } = await apiClient.post('/farms', farm)
  return data
}

export async function fetchFarmZones(farmId) {
  const { data } = await apiClient.get(`/farms/${encodeURIComponent(farmId)}/zones`)
  return data
}

export async function createFarmZone(farmId, zone) {
  const { data } = await apiClient.post(
    `/farms/${encodeURIComponent(farmId)}/zones`,
    zone,
  )
  return data
}

export async function fetchFarmCrops(farmId) {
  const { data } = await apiClient.get(`/farms/${encodeURIComponent(farmId)}/crops`)
  return data
}

export async function createFarmCrop(farmId, crop) {
  const { data } = await apiClient.post(
    `/farms/${encodeURIComponent(farmId)}/crops`,
    crop,
  )
  return data
}

export async function fetchCrop(cropId) {
  const { data } = await apiClient.get(`/crops/${encodeURIComponent(cropId)}`)
  return data
}

export function saveAccessToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token)
}

export function getAccessToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function clearAccessToken() {
  sessionStorage.removeItem(TOKEN_KEY)
}

export function getApiErrorMessage(error) {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return 'The request timed out. Please try again.'
    }

    if (!error.response) {
      return 'The backend could not be reached. Check that the API is running.'
    }

    if (
      error.response.status === 401
      && error.config?.url !== '/auth/login'
      && error.config?.url !== '/auth/register'
    ) {
      return 'Your session is missing, invalid, or expired. A valid access token is required for protected data.'
    }

    const detail = error.response.data?.detail
    if (typeof detail === 'string') {
      return detail
    }

    if (Array.isArray(detail)) {
      return detail.map((item) => item.msg).filter(Boolean).join(' ')
    }

    return `The backend returned HTTP ${error.response.status}.`
  }

  return 'An unexpected error occurred. Please try again.'
}
