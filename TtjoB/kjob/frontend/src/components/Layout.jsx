import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import client from '../api/client';

export const Layout = ({ children }) => {
  const location = useLocation();
  const [apiConnected, setApiConnected] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const checkConnection = async () => {
      try {
        await client.get('/health');
        setApiConnected(true);
      } catch (e) {
        setApiConnected(false);
      }
    };
    checkConnection();
    const interval = setInterval(checkConnection, 10000);
    return () => clearInterval(interval);
  }, []);

  const menuItems = [
    { path: '/', label: 'Scraping', icon: '⚡' },
    { path: '/results', label: 'Offres d\'emploi', icon: '💼' },
    { path: '/analytics', label: 'Analytiques', icon: '📊' },
    { path: '/import-export', label: 'Import / Export', icon: '📥' },
  ];

  return (
    <div className="app-container">
      {/* Mobile Navbar Header */}
      <header className="mobile-header">
        <div className="logo-text">🚀 QuickHire</div>
        <button className="menu-toggle" onClick={() => setMobileMenuOpen(!mobileMenuOpen)}>
          {mobileMenuOpen ? '✕' : '☰'}
        </button>
      </header>

      {/* Sidebar */}
      <aside className={`sidebar ${mobileMenuOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <span className="brand-logo">🚀</span>
          <span className="brand-text">QuickHire</span>
        </div>
        
        <nav className="sidebar-nav">
          {menuItems.map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`nav-item ${isActive ? 'active' : ''}`}
                onClick={() => setMobileMenuOpen(false)}
              >
                <span className="nav-icon">{item.icon}</span>
                <span className="nav-label">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="api-badge">
            <span className={`badge-dot ${apiConnected ? 'connected' : 'disconnected'}`}></span>
            <span className="badge-text">{apiConnected ? 'API Connectée' : 'API Déconnectée'}</span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="main-content">
        <div className="content-inner">
          {children}
        </div>
      </main>
    </div>
  );
};
export default Layout;
