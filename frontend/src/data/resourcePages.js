import {
  Activity,
  Bell,
  ChartColumn,
  CloudSun,
  Layers3,
  Lightbulb,
} from 'lucide-react'

export const resourcePages = {
  sensors: {
    title: 'Sensors',
    description: 'Review device inventory and environmental observations.',
    icon: Activity,
    emptyTitle: 'Sensor readings are not available yet',
    emptyDescription:
      'The backend does not currently expose sensor or readings APIs. No readings or device counts are displayed.',
    action: 'Add device',
  },
  risk: {
    title: 'Risk Prediction',
    description: 'Explore explainable environmental risk assessments.',
    icon: CloudSun,
    emptyTitle: 'Risk assessments are not available yet',
    emptyDescription:
      'The backend does not expose an environmental-risk endpoint. No risk estimates or predictions are shown.',
    action: 'Run assessment',
  },
  fusion: {
    title: 'Sensor Fusion',
    description: 'Bring crop, environmental, and historical context together.',
    icon: Layers3,
    emptyTitle: 'Fusion assessments are not available yet',
    emptyDescription:
      'The backend does not expose a sensor-fusion endpoint. No combined assessments are being generated or displayed.',
    action: 'Create assessment',
  },
  alerts: {
    title: 'Alerts',
    description: 'Review notifications that need attention.',
    icon: Bell,
    emptyTitle: 'Alerts cannot be checked yet',
    emptyDescription:
      'The backend does not expose an alerts endpoint. This page cannot verify whether alerts exist.',
    action: 'View alerts',
  },
  recommendations: {
    title: 'Recommendations',
    description: 'Review recommendations tied to evidence and field context.',
    icon: Lightbulb,
    emptyTitle: 'Recommendations are not available yet',
    emptyDescription:
      'The backend does not expose a recommendations endpoint. No recommendations are fabricated or displayed.',
    action: 'View recommendations',
  },
  analytics: {
    title: 'Analytics',
    description: 'Explore historical patterns when real observations are available.',
    icon: ChartColumn,
    emptyTitle: 'Analytics are not available yet',
    emptyDescription:
      'The backend does not expose analytics or historical-reading endpoints. Charts will remain empty until real data is available.',
    action: 'Explore analytics',
  },
}
