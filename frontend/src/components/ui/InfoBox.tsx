import React from 'react';

type Variant = 'green' | 'gold' | 'red';

const styles: Record<Variant, string> = {
  green: 'bg-brand-green-light text-brand-green-dark border-brand-green',
  gold:  'bg-brand-gold-light text-brand-gold-dark border-brand-gold',
  red:   'bg-brand-red-light text-brand-red-dark border-brand-red',
};

const icons: Record<Variant, string> = {
  green: 'ℹ️',
  gold:  '⚠️',
  red:   '⛔',
};

interface InfoBoxProps {
  children: React.ReactNode;
  variant?: Variant;
}

const InfoBox: React.FC<InfoBoxProps> = ({ children, variant = 'green' }) => (
  <div className={`flex gap-2 items-start text-xs leading-relaxed rounded-lg border px-3 py-2.5 mt-3 ${styles[variant]}`}>
    <span className="shrink-0 mt-0.5">{icons[variant]}</span>
    <span>{children}</span>
  </div>
);

export default InfoBox;
