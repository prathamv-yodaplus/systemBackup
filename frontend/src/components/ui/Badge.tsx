import React from 'react';

type Variant = 'green' | 'red' | 'gold' | 'gray';

const styles: Record<Variant, string> = {
  green: 'bg-brand-green-light text-brand-green-dark',
  red:   'bg-brand-red-light text-brand-red-dark',
  gold:  'bg-brand-gold-light text-brand-gold-dark',
  gray:  'bg-gray-100 text-brand-muted',
};

interface BadgeProps {
  children: React.ReactNode;
  variant?: Variant;
}

const Badge: React.FC<BadgeProps> = ({ children, variant = 'green' }) => (
  <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold tracking-wide ${styles[variant]}`}>
    {children}
  </span>
);

export default Badge;
