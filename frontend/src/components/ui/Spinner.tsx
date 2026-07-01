import React from 'react';

interface SpinnerProps {
  label?: string;
}

const Spinner: React.FC<SpinnerProps> = ({ label = 'Processing…' }) => (
  <div className="flex flex-col items-center justify-center gap-3 py-10">
    <div className="w-10 h-10 rounded-full border-4 border-brand-gold border-t-transparent spin" />
    <p className="text-sm font-semibold text-brand-gold-dark">{label}</p>
  </div>
);

export default Spinner;
