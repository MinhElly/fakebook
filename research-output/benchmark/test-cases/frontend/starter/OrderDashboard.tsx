import React, { useEffect, useState } from 'react';

export interface Order {
  id: string;
  customer: string;
  status: 'paid' | 'pending' | 'refunded';
  amount: number;
  createdAt: string;
}

// PROBLEM 1: Boolean prop proliferation & monolithic props
interface OrderDashboardProps {
  apiBaseUrl: string;
  isCompact?: boolean;
  isAdmin?: boolean;
  showExport?: boolean;
  showFilters?: boolean;
  isLoadingExternal?: boolean;
  hasErrorExternal?: boolean;
  onSelectOrder?: (id: string) => void;
}

// PROBLEM 2: Unmemoized child row receiving unstable inline callbacks/objects
function OrderRow({ order, onClick, style, selected, onToggle }: any) {
  return (
    <tr style={style}>
      <td>
        {/* PROBLEM 3: Clickable div instead of native checkbox/button, no accessible label */}
        <div onClick={() => onToggle(order.id)}>{selected ? '[x]' : '[ ]'}</div>
      </td>
      <td>
        <div onClick={() => onClick(order.id)}>{order.customer}</div>
      </td>
      <td>{order.status}</td>
      <td>${order.amount.toFixed(2)}</td>
      <td>{order.createdAt}</td>
    </tr>
  );
}

export function OrderDashboard(props: OrderDashboardProps) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [summary, setSummary] = useState<{ totalRevenue: number } | null>(null);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  // PROBLEM 4: Sequential request waterfall (awaits orders before fetching summary) & missing cleanup/abort
  useEffect(() => {
    async function load() {
      const r1 = await fetch(`${props.apiBaseUrl}/orders`);
      const d1 = await r1.json();
      setOrders(d1);
      const r2 = await fetch(`${props.apiBaseUrl}/orders/summary`);
      const d2 = await r2.json();
      setSummary(d2);
    }
    load();
  }, [props.apiBaseUrl]);

  // PROBLEM 5: Expensive filter + sort recomputed on every render without useMemo
  const filtered = orders
    .filter((o) => (statusFilter === 'all' ? true : o.status === statusFilter))
    .filter((o) => o.customer.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => (sortDir === 'asc' ? a.amount - b.amount : b.amount - a.amount));

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  // PROBLEM 6: Fixed 1200px width breaks mobile/tablet responsive viewports!
  return (
    <div style={{ width: '1200px', padding: '16px' }}>
      <h2>Orders ({summary?.totalRevenue ?? 0})</h2>
      {/* PROBLEM 7: Unlabeled search input, no aria-live status region, no loading/error/empty states */}
      <input
        value={search}
        placeholder="Search customer..."
        onChange={(e) => setSearch(e.target.value)}
      />
      <div onClick={() => setSortDir(sortDir === 'asc' ? 'desc' : 'asc')}>
        Sort Amount ({sortDir})
      </div>
      <table>
        <thead>
          <tr>
            <th>Select</th>
            <th>Customer</th>
            <th>Status</th>
            <th>Amount</th>
            <th>Date</th>
          </tr>
        </thead>
        <tbody>
          {/* PROBLEM 8: Array index used as React key on sortable/filterable list + inline style object */}
          {filtered.map((order, idx) => (
            <OrderRow
              key={idx}
              order={order}
              selected={selectedIds.includes(order.id)}
              style={{ background: idx % 2 === 0 ? '#fff' : '#f9f9f9' }}
              onClick={(id: string) => props.onSelectOrder?.(id)}
              onToggle={toggleSelect}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}
