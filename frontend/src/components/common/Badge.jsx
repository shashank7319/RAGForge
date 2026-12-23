import React from 'react';

export function Badge({ children, variant = 'gray', size = 'sm', className = '' }) {
  const variantClasses = {
    gray: 'bg-slate-100 text-slate-700 border-slate-200',
    blue: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    green: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    yellow: 'bg-amber-50 text-amber-700 border-amber-200',
    red: 'bg-rose-50 text-rose-700 border-rose-200',
    purple: 'bg-purple-50 text-purple-700 border-purple-200',
  }[variant] || 'bg-slate-100 text-slate-700 border-slate-200';

  const sizeClasses = {
    xs: 'text-[10px] px-1.5 py-0.5 font-medium',
    sm: 'text-xs px-2 py-0.5 font-medium',
    md: 'text-sm px-2.5 py-1 font-medium',
  }[size] || 'text-xs px-2 py-0.5 font-medium';

  return (
    <span
      className={`inline-flex items-center rounded-full border ${variantClasses} ${sizeClasses} ${className}`}
    >
      {children}
    </span>
  );
}

export default Badge;

