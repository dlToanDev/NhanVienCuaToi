import { toCsv } from './csv.js';

export function ExportButton({ orders }) {
  const download = () => {
    const url = URL.createObjectURL(new Blob([toCsv(orders)], { type: 'text/csv' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'orders.csv';
    link.click();
    URL.revokeObjectURL(url);
  };
  return <button data-testid="orders-export" onClick={download}>Xuất CSV</button>;
}
