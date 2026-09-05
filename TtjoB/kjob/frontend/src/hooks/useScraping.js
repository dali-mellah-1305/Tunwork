import { useState, useEffect, useRef, useCallback } from 'react';
import { startScraping as apiStart, stopScraping as apiStop, getStatus } from '../api/scrapingApi';

export const useScraping = () => {
  const [isRunning, setIsRunning] = useState(false);
  const [logs, setLogs] = useState([]);
  const [status, setStatus] = useState({
    status: 'idle',
    inserted: 0,
    dups: 0,
    sources_used: '',
  });
  const [error, setError] = useState(null);
  
  const pollingRef = useRef(null);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getStatus();
      setStatus({
        status: data.status,
        inserted: data.inserted,
        dups: data.dups,
        sources_used: data.sources_used,
      });
      setLogs(data.logs || []);
      
      if (data.status !== 'running') {
        setIsRunning(false);
        if (pollingRef.current) {
          clearInterval(pollingRef.current);
          pollingRef.current = null;
        }
      }
    } catch (err) {
      setError(err.message || "Erreur lors du suivi de l'état.");
    }
  }, []);

  const startScraping = async (config) => {
    setError(null);
    setIsRunning(true);
    setLogs(['[System] Initialisation du scraper...']);
    setStatus({
      status: 'running',
      inserted: 0,
      dups: 0,
      sources_used: config.source,
    });
    try {
      await apiStart(config);
      // Immediately fetch once, then start interval
      fetchStatus();
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
      }
      pollingRef.current = setInterval(fetchStatus, 2000);
    } catch (err) {
      setError(err.message);
      setIsRunning(false);
    }
  };

  const stopScraping = async () => {
    try {
      await apiStop();
      fetchStatus();
    } catch (err) {
      setError(err.message);
    }
  };

  // Poll on mount if already running
  useEffect(() => {
    const checkInitialStatus = async () => {
      try {
        const data = await getStatus();
        if (data.status === 'running') {
          setIsRunning(true);
          setLogs(data.logs || []);
          setStatus({
            status: data.status,
            inserted: data.inserted,
            dups: data.dups,
            sources_used: data.sources_used,
          });
          pollingRef.current = setInterval(fetchStatus, 2000);
        } else {
          setStatus(data);
          setLogs(data.logs || []);
        }
      } catch (e) {
        console.error("Failed to check initial scraping status:", e);
      }
    };
    checkInitialStatus();

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
      }
    };
  }, [fetchStatus]);

  return {
    isRunning,
    logs,
    status,
    error,
    startScraping,
    stopScraping,
  };
};
export default useScraping;
