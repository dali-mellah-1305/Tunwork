import React from 'react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid
} from 'recharts';

const COLORS = ['#7c3aed', '#3b82f6', '#10b981', '#f59e0b', '#ec4899', '#64748b'];

const CustomTooltip = ({ active, payload }) => {
  if (active && payload && payload.length) {
    return (
      <div className="custom-tooltip" style={{ background: 'rgba(15, 15, 26, 0.95)', border: '1px solid rgba(255,255,255,0.1)', padding: '10px 14px', borderRadius: '8px', fontSize: '13px' }}>
        <p className="label" style={{ margin: 0, fontWeight: 600 }}>{`${payload[0].name}`}</p>
        <p className="intro" style={{ margin: '4px 0 0', color: 'var(--accent-secondary)' }}>{`Offres : ${payload[0].value}`}</p>
      </div>
    );
  }
  return null;
};

export const SourceChart = ({ jobs }) => {
  const counts = jobs.reduce((acc, job) => {
    const src = job.source || 'Autre';
    acc[src] = (acc[src] || 0) + 1;
    return acc;
  }, {});

  const data = Object.keys(counts).map((key) => ({
    name: key,
    value: counts[key]
  }));

  return (
    <div className="card chart-card" style={{ height: '320px' }}>
      <h4 className="chart-title" style={{ marginBottom: '16px', fontSize: '15px', fontWeight: 600 }}>Répartition par Source</h4>
      <ResponsiveContainer width="100%" height="80%">
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            innerRadius={60}
            outerRadius={85}
            paddingAngle={5}
            dataKey="value"
          >
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
          <Legend formatter={(value) => <span style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>{value}</span>} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
};

export const ContractChart = ({ jobs }) => {
  const counts = jobs.reduce((acc, job) => {
    const type = job.contract_type || 'Indéterminé';
    acc[type] = (acc[type] || 0) + 1;
    return acc;
  }, {});

  const data = Object.keys(counts)
    .map((key) => ({ name: key, value: counts[key] }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6);

  return (
    <div className="card chart-card" style={{ height: '320px' }}>
      <h4 className="chart-title" style={{ marginBottom: '16px', fontSize: '15px', fontWeight: 600 }}>Types de Contrats</h4>
      <ResponsiveContainer width="100%" height="80%">
        <BarChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis dataKey="name" stroke="var(--text-muted)" tick={{ fontSize: 11 }} />
          <YAxis stroke="var(--text-muted)" tick={{ fontSize: 11 }} />
          <Tooltip content={<CustomTooltip />} />
          <Bar dataKey="value" radius={[4, 4, 0, 0]}>
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[(index + 2) % COLORS.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};

export const LocationChart = ({ jobs }) => {
  const counts = jobs.reduce((acc, job) => {
    let loc = job.location || 'Tunisie';
    loc = loc.split(',')[0].split('-')[0].trim();
    if (loc) {
      acc[loc] = (acc[loc] || 0) + 1;
    }
    return acc;
  }, {});

  const data = Object.keys(counts)
    .map((key) => ({ name: key, value: counts[key] }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 8);

  return (
    <div className="card chart-card" style={{ height: '320px' }}>
      <h4 className="chart-title" style={{ marginBottom: '16px', fontSize: '15px', fontWeight: 600 }}>Top Villes</h4>
      <ResponsiveContainer width="100%" height="80%">
        <BarChart layout="vertical" data={data} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis type="number" stroke="var(--text-muted)" tick={{ fontSize: 11 }} />
          <YAxis dataKey="name" type="category" stroke="var(--text-muted)" tick={{ fontSize: 11 }} width={80} />
          <Tooltip content={<CustomTooltip />} />
          <Bar dataKey="value" radius={[0, 4, 4, 0]}>
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[(index + 4) % COLORS.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};

export const IndustryChart = ({ jobs }) => {
  const counts = jobs.reduce((acc, job) => {
    const ind = job.industry || 'Non spécifié';
    acc[ind] = (acc[ind] || 0) + 1;
    return acc;
  }, {});

  const data = Object.keys(counts)
    .map((key) => ({ name: key, value: counts[key] }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 8);

  return (
    <div className="card chart-card" style={{ height: '320px' }}>
      <h4 className="chart-title" style={{ marginBottom: '16px', fontSize: '15px', fontWeight: 600 }}>Secteurs Activités</h4>
      <ResponsiveContainer width="100%" height="80%">
        <BarChart layout="vertical" data={data} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis type="number" stroke="var(--text-muted)" tick={{ fontSize: 11 }} />
          <YAxis dataKey="name" type="category" stroke="var(--text-muted)" tick={{ fontSize: 11 }} width={90} />
          <Tooltip content={<CustomTooltip />} />
          <Bar dataKey="value" radius={[0, 4, 4, 0]}>
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[(index + 1) % COLORS.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};
