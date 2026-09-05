import { useState, useEffect } from 'react';
import { getMetadata } from '../api/jobsApi';

export const useMetadata = () => {
  const [metadata, setMetadata] = useState({
    sources: [],
    contract_types: [],
    locations: [],
    industries: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchMeta = async () => {
      try {
        const data = await getMetadata();
        setMetadata(data);
      } catch (err) {
        setError(err.message || 'Erreur lors du chargement des métadonnées.');
      } finally {
        setLoading(false);
      }
    };
    fetchMeta();
  }, []);

  return { metadata, loading, error };
};
export default useMetadata;
