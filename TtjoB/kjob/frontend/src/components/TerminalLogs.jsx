import React, { useEffect, useRef } from 'react';

export const TerminalLogs = ({ logs, isRunning }) => {
  const terminalEndRef = useRef(null);

  useEffect(() => {
    if (terminalEndRef.current) {
      terminalEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs]);

  return (
    <div className="card terminal-container" style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: '400px', padding: 0, overflow: 'hidden' }}>
      <div className="terminal-header" style={{ display: 'flex', alignItems: 'center', background: '#13131f', padding: '10px 16px', borderBottom: '1px solid var(--border-color)' }}>
        <div className="terminal-buttons" style={{ display: 'flex', gap: '6px', marginRight: '16px' }}>
          <span className="dot" style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#ef4444', display: 'inline-block' }}></span>
          <span className="dot" style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#f59e0b', display: 'inline-block' }}></span>
          <span className="dot" style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#22c55e', display: 'inline-block' }}></span>
        </div>
        <span className="terminal-title" style={{ fontSize: '13px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>console@quickhire:~</span>
      </div>
      <div className="terminal-body" style={{ flex: 1, background: '#09090e', padding: '16px', overflowY: 'auto', fontFamily: 'var(--font-mono)', fontSize: '12px', color: '#4ade80', minHeight: '350px', maxHeight: '550px' }}>
        {logs.length === 0 ? (
          <div className="terminal-idle" style={{ color: 'var(--text-muted)' }}>
            Prêt pour l'exécution... Lancez le scraping pour voir les logs en temps réel.
          </div>
        ) : (
          logs.map((log, index) => (
            <div key={index} className="terminal-line" style={{ marginBottom: '4px', wordBreak: 'break-all', lineHeight: '1.4' }}>
              {log}
            </div>
          ))
        )}
        {isRunning && (
          <div className="terminal-line cursor-line" style={{ display: 'flex', alignItems: 'center', marginTop: '4px' }}>
            <span className="terminal-cursor" style={{ width: '8px', height: '15px', background: '#4ade80', animation: 'blink 1s step-end infinite', display: 'inline-block' }}></span>
          </div>
        )}
        <div ref={terminalEndRef} />
      </div>
    </div>
  );
};
export default TerminalLogs;
