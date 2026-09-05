import client from './client';

export const startScraping = async (config) => {
  const response = await client.post('/scraping/start', config);
  return response.data;
};

export const stopScraping = async () => {
  const response = await client.post('/scraping/stop');
  return response.data;
};

export const getStatus = async () => {
  const response = await client.get('/scraping/status');
  return response.data;
};

export const getLogs = async () => {
  const response = await client.get('/scraping/logs');
  return response.data;
};
