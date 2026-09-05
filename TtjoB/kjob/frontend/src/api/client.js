import axios from 'axios';

const client = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Response interceptor to format errors nicely
client.interceptors.response.use(
  (response) => response,
  (error) => {
    const customError = {
      message: 'Une erreur inattendue est survenue.',
      status: error.response?.status,
      data: error.response?.data,
    };

    if (error.response) {
      customError.message = error.response.data?.error || error.response.data?.detail || `Erreur serveur (${error.response.status})`;
    } else if (error.request) {
      customError.message = 'Impossible de contacter le serveur backend. Veuillez vérifier votre connexion.';
    } else {
      customError.message = error.message;
    }

    return Promise.reject(customError);
  }
);

export default client;
