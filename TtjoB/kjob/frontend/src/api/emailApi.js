import client from './client';

export const sendItJobsEmail = async (maxJobs) => {
  const response = await client.post('/email/send-it-jobs', { max_jobs: maxJobs });
  return response.data;
};

export const uploadFile = async (file) => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await client.post('/import/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};
