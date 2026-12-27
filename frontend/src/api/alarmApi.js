import api from './axios';

export const uploadAlarmFile = async (file) => {
  const formData = new FormData();
  formData.append('file', file);

  const response = await api.post('/alarms/upload', formData, {
    params: {
      include_alarms: true,
      include_details: true,
    },
  });

  if (!response.data?.success || !response.data?.dashboard) {
    throw new Error('The backend did not return a valid dashboard.');
  }

  return response.data.dashboard;
};

export const getBackendHealth = async () => {
  const response = await api.get('/health');
  return response.data;
};

export const getEngineers = async (adminToken) => {
  const response = await api.get('/admin/engineers', {
    headers: { 'X-Admin-Token': adminToken },
  });

  const data = response.data;

  return Array.isArray(data) ? data : data.engineers || [];
};

export const getLatestDashboard = async () => {
  const response = await api.get('/alarms/latest', {
    params: {
      include_alarms: true,
      include_details: true,
    },
  });
  if (!response.data?.success || !response.data?.dashboard) {
    return null;
  }
  return response.data.dashboard;
};
