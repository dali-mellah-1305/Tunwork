export const downloadCSV = () => {
  window.open('/api/exports/csv', '_blank');
};

export const downloadJSON = () => {
  window.open('/api/exports/json', '_blank');
};

export const downloadExcel = () => {
  window.open('/api/exports/excel', '_blank');
};
