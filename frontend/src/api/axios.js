
import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000",
  timeout: 120000,
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.detail ||
      error.message ||
      "Unable to communicate with the backend.";

    return Promise.reject(new Error(
      typeof message === "string" ? message : JSON.stringify(message)
    ));
  }
);

export default api;
