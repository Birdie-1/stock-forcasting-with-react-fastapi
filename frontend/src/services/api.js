import toast from 'react-hot-toast';
import { API_URL } from '../constants';

async function readError(response, fallback) {
  const error = await response.json();
  return new Error(error.detail || fallback);
}

/** Fetch JSON from the API. Errors are shown as a toast and re-thrown. */
export const apiCall = async (endpoint, options = {}) => {
  try {
    const response = await fetch(`${API_URL}${endpoint}`, options);
    if (!response.ok) throw await readError(response, 'API Error');
    return await response.json();
  } catch (error) {
    toast.error(error.message);
    throw error;
  }
};

/** Send a JSON body (POST/PUT) through apiCall. */
export const sendJson = (endpoint, method, body) =>
  apiCall(endpoint, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

/** Upload a file (plus any extra form fields) as multipart form data. Throws on failure without showing a toast. */
export const uploadFile = async (endpoint, file, fields = {}) => {
  const formData = new FormData();
  formData.append('file', file);
  for (const [name, value] of Object.entries(fields)) formData.append(name, value);
  const response = await fetch(`${API_URL}${endpoint}`, { method: 'POST', body: formData });
  if (!response.ok) throw await readError(response, 'Upload failed');
  return response.json();
};
