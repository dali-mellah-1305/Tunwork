import React from 'react';

export const KPICards = ({ jobs }) => {
  const total = jobs.length;
  
  const keejobCount = jobs.filter(j => (j.source || '').toLowerCase().includes('keejob')).length;
  const tunisieCount = jobs.filter(j => (j.source || '').toLowerCase().includes('tunisie')).length;
  
  const itCount = jobs.filter(job => {
    const title = (job.title || '').toLowerCase();
    const ind = (job.industry || '').toLowerCase();
    if (ind.includes('informatique') || ind.includes('telecom')) return true;
    const itKeywords = ['developpeur', 'developer', 'informatique', 'logiciel', 'software', 'python', 'java', 'javascript', 'frontend', 'backend', 'fullstack', 'devops', 'cloud', 'sysadmin', 'réseau', 'data', 'database', 'cybersecurite', 'flutter', 'react', 'angular', 'net', 'sql'];
    return itKeywords.some(kw => title.includes(kw));
  }).length;

  const cards = [
    { label: 'Total des Offres', value: total, icon: '💼', color: 'var(--accent-primary)' },
    { label: 'Offres Keejob', value: keejobCount, icon: '🟣', color: '#7c3aed' },
    { label: 'Offres TunisieTravail', value: tunisieCount, icon: '🔵', color: '#3b82f6' },
    { label: 'Offres IT Détectées', value: itCount, icon: '🚀', color: '#22c55e' },
  ];

  return (
    <div className="kpi-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '20px', marginBottom: '24px' }}>
      {cards.map((card, i) => (
        <div key={i} className="card kpi-card" style={{ display: 'flex', alignItems: 'center', padding: '20px', borderLeft: `4px solid ${card.color}` }}>
          <div className="kpi-icon" style={{ fontSize: '28px', marginRight: '16px', background: 'rgba(255,255,255,0.03)', width: '50px', height: '50px', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {card.icon}
          </div>
          <div>
            <div className="kpi-value" style={{ fontSize: '24px', fontWeight: 800, color: 'var(--text-primary)', lineHeight: '1.2' }}>{card.value}</div>
            <div className="kpi-label" style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px', textTransform: 'uppercase', letterSpacing: '0.5px' }}>{card.label}</div>
          </div>
        </div>
      ))}
    </div>
  );
};
export default KPICards;
