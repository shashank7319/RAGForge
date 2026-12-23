import React from 'react';
import { Info, Sparkles, Cpu, Layers, Key, BarChart3 } from 'lucide-react';
import Badge from './Badge';

export function PhaseNotice({
  phaseNumber,
  phaseTitle,
  description,
  variant = 'blue',
  className = '',
}) {
  const iconMap = {
    4: Layers,
    5: Cpu,
    6: Sparkles,
    7: Key,
    8: BarChart3,
  };

  const Icon = iconMap[phaseNumber] || Info;

  return (
    <div
      className={`rounded-xl border border-indigo-100 bg-gradient-to-r from-indigo-50/70 via-slate-50 to-indigo-50/30 p-5 ${className}`}
    >
      <div className="flex items-start gap-3.5">
        <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
          <Icon className="h-5 w-5" />
        </div>
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span className="font-semibold text-slate-900 text-sm">
              {phaseTitle}
            </span>
            <Badge variant="purple" size="xs">
              Phase {phaseNumber} — Planned
            </Badge>
          </div>
          <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
            {description}
          </p>
        </div>
      </div>
    </div>
  );
}

export default PhaseNotice;

