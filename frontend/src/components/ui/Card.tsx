import React from 'react';

interface CardProps {
  children: React.ReactNode;
  title?: string;
  subtitle?: string;
  className?: string;
}

const Card: React.FC<CardProps> = ({ children, title, subtitle, className = '' }) => (
  <div className={`bg-brand-card rounded-2xl border border-brand-border shadow-sm p-6 fade-in ${className}`}>
    {(title || subtitle) && (
      <div className="mb-4">
        {title    && <h3 className="text-base font-bold text-brand-text">{title}</h3>}
        {subtitle && <p className="text-xs text-brand-muted mt-0.5">{subtitle}</p>}
        <div className="border-b border-brand-border mt-3" />
      </div>
    )}
    {children}
  </div>
);

export default Card;
